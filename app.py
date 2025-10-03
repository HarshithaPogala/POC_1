from flask import Flask, request, render_template_string
import os
import fitz  # PyMuPDF for PDFs
from PIL import Image
import pytesseract
from docx import Document
from pptx import Presentation
import openpyxl
import csv
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import google.generativeai as genai  # Google Gemini
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GEN_API_KEY"))

for m in genai.list_models():
    print(m.name, "->", m.supported_generation_methods)

# ---------------- Load environment variables ----------------
load_dotenv()
GEN_API_KEY = os.getenv("GEN_API_KEY")  # Your Gemini API key
genai.configure(api_key=GEN_API_KEY)

# ---------------- Flask app setup ----------------
app = Flask(__name__)
UPLOAD_FOLDER = "./uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- AI Response Function ----------------
def get_ai_response(prompt):
    model = genai.models.TextModel("gemini-1.5-flash")  # or "gemini-1.5-pro"
    response = model.generate(prompt=prompt)
    return response.output_text

# ---------------- Extraction Functions ----------------
def extract_text_from_pdf(file_path):
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        page_text = page.get_text()
        if page_text.strip():
            text += page_text
        else:
            pix = page.get_pixmap()
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            text += pytesseract.image_to_string(img)
    return text

def extract_text_from_docx(file_path):
    doc = Document(file_path)
    return "\n".join([para.text for para in doc.paragraphs])

def extract_text_from_pptx(file_path):
    prs = Presentation(file_path)
    text = ""
    for slide in prs.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text"):
                text += shape.text + "\n"
    return text

def extract_text_from_txt(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def extract_text_from_md(file_path):
    return extract_text_from_txt(file_path)

def extract_text_from_csv(file_path):
    text = ""
    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            text += " ".join(row) + "\n"
    return text

def extract_text_from_xlsx(file_path):
    wb = openpyxl.load_workbook(file_path, data_only=True)
    text = ""
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            text += " ".join([str(cell) if cell is not None else "" for cell in row]) + "\n"
    return text

def extract_text_from_odt(file_path):
    return extract_text_from_txt(file_path)

# ---------------- Mapping ----------------
EXTRACTORS = {
    "pdf": extract_text_from_pdf,
    "docx": extract_text_from_docx,
    "pptx": extract_text_from_pptx,
    "txt": extract_text_from_txt,
    "md": extract_text_from_md,
    "csv": extract_text_from_csv,
    "xlsx": extract_text_from_xlsx,
    "odt": extract_text_from_odt,
}

# ---------------- Prompt Generator ----------------
def generate_prompt(brd_text):
    return f"""
You are an AI business analyst.
Analyze the following BRD document and extract:
- Business goals
- Project scope
- Objectives
- Stakeholders
- Key requirements

BRD Text:
{brd_text}
"""

# ---------------- Routes ----------------
@app.route("/")
def home():
    return "<h1>Welcome to File Analysis App</h1><p>Go to /upload to upload files.</p>"

@app.route("/upload", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        if "file" not in request.files:
            return "No file part in the request", 400
        file = request.files["file"]
        if file.filename == "":
            return "No selected file", 400

        # Save uploaded file
        filename = secure_filename(file.filename)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        # Extract text
        ext = filename.lower().split(".")[-1]
        extractor = EXTRACTORS.get(ext)
        if extractor is None:
            return "Unsupported file type.", 400

        try:
            brd_text = extractor(file_path)
        except Exception as e:
            return f"Error extracting text: {e}", 500

        prompt = generate_prompt(brd_text)
        ai_response = get_ai_response(prompt)
        return f"<h2>AI Analysis:</h2><pre>{ai_response}</pre>"

    return render_template_string("""
        <h2>Upload a BRD file</h2>
        <form method="POST" enctype="multipart/form-data">
            <input type="file" name="file">
            <input type="submit" value="Upload">
        </form>
    """)

if __name__ == "__main__":
    app.run(debug=True)
