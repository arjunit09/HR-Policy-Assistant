# HR Policy Assistant – AI-Powered RAG Chatbot

An AI-powered HR Policy Assistant that allows users to ask questions about HR policies in natural language and receive context-based answers with relevant PDF source references.

## Key Features

- Ask questions about HR policies using natural language.
- PDF document ingestion and text extraction.
- Text chunking with overlap.
- Semantic search using Sentence Transformers.
- Vector storage and retrieval using ChromaDB.
- Context-grounded answer generation using Google Gemini.
- PDF source references for answer verification.
- Suggested questions for easy interaction.
- Document management interface.
- User feedback on AI-generated answers.
- Responsive dark-themed web interface.

## How It Works

1. **Document Upload:** HR policy PDFs are provided to the system.
2. **Text Extraction:** Text is extracted from PDF files using PyPDF.
3. **Text Chunking:** Extracted content is split into smaller overlapping chunks.
4. **Embedding Generation:** Sentence Transformers converts chunks into vector embeddings.
5. **Vector Storage:** Embeddings and metadata are stored in ChromaDB.
6. **Semantic Retrieval:** Relevant policy chunks are retrieved based on the user's question.
7. **AI Answer Generation:** Gemini generates an answer using the retrieved context and provides source references.

## Technology Stack

- **Backend:** Python, Flask
- **LLM:** Google Gemini API
- **Embeddings:** Sentence Transformers (all-MiniLM-L6-v2)
- **Vector Database:** ChromaDB
- **PDF Processing:** PyPDF
- **Frontend:** HTML, CSS, JavaScript
- **Environment Management:** Python dotenv

## Installation and Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd YOUR_PROJECT_FOLDER
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows:

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Never commit your actual API key to GitHub.

### 6. Prepare the vector database

Run the document ingestion script:

```bash
python ingest.py
```

This processes the available HR policy PDFs and stores their embeddings in ChromaDB.

### 7. Start the application

```bash
python app.py
```

Open the local application at:

```text
http://127.0.0.1:5000
```

## Sample HR Policy Documents

The repository includes 12 fictional HR policy PDFs created for this RAG learning project.

**Company:** TechNova Solutions (fictional)

**Effective date shown in samples:** 1 April 2026

These documents are demonstration data, not actual company policies or legal advice. Statutory benefits, employment and payroll provisions defer to applicable Indian law and official plan or contract documents.

## Limitations

- Answers depend on the content and quality of the uploaded documents.
- Scanned PDFs may require OCR support.
- AI-generated answers should be verified against the cited source documents.
- The demonstration policy documents are fictional and must not be treated as real company rules.

## Future Improvements

- Support for additional document formats.
- Improved retrieval and evaluation techniques.
- More advanced document processing.
- Persistent production database and storage.
- Authentication and multi-user support.

## Disclaimer

This project is developed for educational and demonstration purposes. It does not provide legal, financial or official HR advice.
