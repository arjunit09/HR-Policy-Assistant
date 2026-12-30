import os
from pathlib import Path
import re
import chromadb
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer


def extract_all_pdfs(documents_dir="documents"):
    """Extract text page by page from all PDF files in documents_dir."""
    docs_path = Path(documents_dir)
    if not docs_path.exists():
        print(f"Warning: Folder '{documents_dir}' does not exist.")
        return []

    pdf_files = sorted(docs_path.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in '{documents_dir}'.")
        return []

    page_records = []

    for pdf_path in pdf_files:
        try:
            reader = PdfReader(pdf_path)
            pages_processed = 0

            for page_number, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if not text:
                    print(f"Warning: Skipping empty page {page_number} in '{pdf_path.name}'.")
                    continue

                page_records.append({
                    "source": pdf_path.name,
                    "page": page_number,
                    "text": text,
                })
                pages_processed += 1

            print(f"Processed '{pdf_path.name}': {pages_processed} non-empty page(s).")

        except Exception as exc:
            print(f"Error: Could not read '{pdf_path.name}': {exc}")

    if page_records:
        first_record = page_records[0]
        preview = first_record["text"][:200].replace("\n", " ")
        print(
            f"\nPreview ({first_record['source']}, page {first_record['page']}): "
            f"{preview}..."
        )

    return page_records


def find_sections(text):
    """Find numbered section headings (e.g., '1. Purpose and Scope') and their positions."""
    pattern = re.compile(r"^(\d+\.\s+[A-Z][^\n]+)$", re.MULTILINE)
    return [(match.start(), match.group(1).strip()) for match in pattern.finditer(text)]


def get_section_for_position(sections, pos):
    """Return the section heading active at character position `pos`, or 'General'."""
    current_section = "General"
    for sec_pos, sec_title in sections:
        if sec_pos <= pos:
            current_section = sec_title
        else:
            break
    return current_section


def chunk_documents(page_records, chunk_size=500, overlap=100):
    """Split extracted page records into overlapping text chunks with metadata."""
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    step = chunk_size - overlap
    chunks = []

    for record in page_records:
        source = record["source"]
        page = record["page"]
        text = record["text"]
        sections = find_sections(text)

        chunk_index = 0
        for start in range(0, len(text), step):
            chunk_text = text[start : start + chunk_size].strip()
            if not chunk_text:
                continue

            chunk_id = f"{source}_p{page}_c{chunk_index}"
            section = get_section_for_position(sections, start)
            chunks.append({
                "chunk_id": chunk_id,
                "source": source,
                "page": page,
                "chunk_index": chunk_index,
                "section": section,
                "text": chunk_text,
            })
            chunk_index += 1

    print(f"\nTotal chunks generated: {len(chunks)}")
    for sample in chunks[:2]:
        print(
            f"Sample chunk [{sample['chunk_id']}] "
            f"(source={sample['source']}, page={sample['page']}): "
            f"{sample['text'][:120].replace(chr(10), ' ')}..."
        )

    return chunks


def generate_embeddings(chunks, model_name="all-MiniLM-L6-v2"):
    """Generate numerical vector embeddings for each chunk using Sentence Transformers."""
    if not chunks:
        print("\nNo chunks to embed.")
        return []

    model = SentenceTransformer(model_name)
    texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(texts)

    embedded_chunks = []
    for chunk, embedding in zip(chunks, embeddings):
        embedded_chunks.append({
            **chunk,
            "embedding": embedding,
        })

    print(f"\nTotal chunks embedded: {len(embedded_chunks)}")
    print(f"Embedding dimensions: {len(embeddings[0])}")
    print(f"First embedding preview (first 5 values): {embeddings[0][:5]}")

    return embedded_chunks


def store_in_chromadb(embedded_chunks, db_path="chroma_db", collection_name="hr_policies"):
    """Store chunk text, embeddings, and metadata in a persistent ChromaDB collection."""
    if not embedded_chunks:
        print("\nNo embedded chunks to store.")
        return None

    client = chromadb.PersistentClient(path=db_path)
    collection = client.get_or_create_collection(name=collection_name)

    ids = [chunk["chunk_id"] for chunk in embedded_chunks]
    documents = [chunk["text"] for chunk in embedded_chunks]
    embeddings = [chunk["embedding"].tolist() for chunk in embedded_chunks]
    metadatas = [
        {
            "source": str(chunk["source"]),
            "page": int(chunk["page"]),
            "chunk_index": int(chunk["chunk_index"]),
            "section": str(chunk.get("section", "General")),
        }
        for chunk in embedded_chunks
    ]

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    print(f"\nTotal records stored in '{collection_name}': {collection.count()}")
    sample = collection.get(limit=1, include=["documents", "metadatas"])
    if sample["ids"]:
        print(
            f"Sample stored record [{sample['ids'][0]}]: "
            f"metadata={sample['metadatas'][0]}, "
            f"text={sample['documents'][0][:120].replace(chr(10), ' ')}..."
        )

    return collection


def ensure_indexed(documents_dir="documents", db_path=None, collection_name="hr_policies"):
    """Index PDFs into ChromaDB once if the collection is currently empty."""
    target_db = db_path or os.getenv("CHROMA_DB_DIR", "chroma_db")
    try:
        client = chromadb.PersistentClient(path=target_db)
        collection = client.get_or_create_collection(name=collection_name)
        existing_count = collection.count()
        if existing_count > 0:
            print(
                f"ChromaDB collection '{collection_name}' already has {existing_count} "
                "indexed chunk(s). Skipping ingestion."
            )
            return existing_count

        print(f"ChromaDB collection '{collection_name}' is empty. Starting one-time PDF ingestion...")
        records = extract_all_pdfs(documents_dir=documents_dir)
        if not records:
            print("Warning: No PDF pages extracted. Skipping embedding and storage.")
            return 0

        chunks = chunk_documents(records)
        if not chunks:
            print("Warning: No text chunks generated.")
            return 0

        embedded_chunks = generate_embeddings(chunks)
        store_in_chromadb(embedded_chunks, db_path=target_db, collection_name=collection_name)
        print(
            f"Ingestion complete: {len(records)} page(s), {len(chunks)} chunk(s) "
            f"indexed into '{target_db}'."
        )
        return len(chunks)
    except Exception as exc:
        print(f"Error during automatic ingestion: {exc}")
        return 0


if __name__ == "__main__":
    ensure_indexed()
