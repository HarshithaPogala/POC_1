# app.py
from flask import Flask, request, render_template_string

import fitz  # PyMuPDF
from PIL import Image
import pytesseract
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
# Google Gemini
import re

from dotenv import load_dotenv
import os
from google import genai

# ---------------- Load environment variables ----------------


load_dotenv()
api_key = os.getenv("GEN_API_KEY")

# ---------------- Flask setup ----------------
app = Flask(__name__)
UPLOAD_FOLDER = "./uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- AI Response Function ----------------
client = genai.Client(api_key=api_key)

def get_ai_response(prompt):
    
     # Generate content
    response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,  # prompt text
    )
    return response.text


# ---------------- PDF Extraction ----------------
def extract_text_from_pdf(file_path):
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        page_text = page.get_text()
        # OCR fallback if page is empty
        if not page_text.strip():
            try:
                pix = page.get_pixmap()
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                page_text = pytesseract.image_to_string(img)
            except Exception:
                page_text = "[Empty page - OCR not available]"
        # Clean text
        page_text = re.sub(r'\s+', ' ', page_text).strip()
        text += page_text + "\n"
         # Check if PDF has no usable text
    lines = text.splitlines()
    if all("[Empty page - OCR not available]" in line for line in lines):
        return None
    return text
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
    return "<h1>Welcome to PDF BRD Analysis App</h1><p>Go to /upload to upload a PDF.</p>"

@app.route("/upload", methods=["GET", "POST"])
def upload_file():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or file.filename == "":
            return "No file selected", 400

        filename = secure_filename(file.filename)
        ext = filename.lower().split(".")[-1]
        if ext != "pdf":
            return "Only PDF files are supported.", 400

        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        try:
            pdf_text = extract_text_from_pdf(file_path)
        except Exception as e:
            return f"Error extracting text: {e}", 500
        finally:
            os.remove(file_path)  # Clean up uploaded file
            # ---- Add this check ----
        # ---- Add this check ----
        if not pdf_text:
            ai_response = """
            **BRD Analysis Report**

            Input Document Status: Empty or unreadable.

            Analysis:
            - Business Goals: Cannot be extracted.
            - Project Scope: Cannot be extracted.
            - Objectives: Cannot be extracted.
            - Stakeholders: Cannot be extracted.
            - Key Requirements: Cannot be extracted.

            Conclusion:
            Please provide a complete BRD document to perform meaningful analysis.
      """
        else:
           prompt = generate_prompt(pdf_text)
        try:
            ai_response = get_ai_response(prompt)
        except Exception as e:
            return f"Error generating AI response: {e}", 500

        return f"<h2>AI Analysis:</h2><pre>{ai_response}</pre>"

    return render_template_string("""
        <h2>Upload a PDF BRD file</h2>
        <form method="POST" enctype="multipart/form-data">
            <input type="file" name="file" accept=".pdf">
            <input type="submit" value="Upload">
        </form>
    """)

# ---------------- Run Flask ----------------
if __name__ == "__main__":
    app.run(debug=True)
