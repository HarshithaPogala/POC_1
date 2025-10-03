import streamlit as st
import fitz  # PyMuPDF
import docx
from PIL import Image
import pytesseract
import io
import tempfile
import json
import re
import os
import google.generativeai as genai
import pptx

# ------------------ Setup ------------------
api_key = os.getenv("GEN_API_KEY") 

genai.configure(api_key=api_key) 
# ------------------ Text Extraction ------------------
def extract_text_from_pdf(file_bytes):
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    text = []
    for page_num in range(doc.page_count):
        page = doc.load_page(page_num)
        page_text = page.get_text("text").strip()
        if page_text:
            text.append(page_text)
        else:
            # OCR fallback
            pix = page.get_pixmap(dpi=200)
            img = Image.open(io.BytesIO(pix.tobytes()))
            text.append(pytesseract.image_to_string(img))
    return "\n\n".join(text)

def extract_text_from_docx(file_bytes):
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        doc = docx.Document(tmp.name)
        return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
    
def extract_text_from_pptx(file_bytes):
    with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        prs = pptx.Presentation(tmp.name)
        text_runs = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text_runs.append(shape.text)
        return "\n\n".join([t.strip() for t in text_runs if t.strip()])

def extract_text(uploaded_file):
    fname = uploaded_file.name.lower()
    if fname.endswith(".pdf"):
        return extract_text_from_pdf(uploaded_file.read())
    elif fname.endswith(".docx"):
        return extract_text_from_docx(uploaded_file.read())
    elif fname.endswith(".txt"):
        return uploaded_file.read().decode("utf-8")
    elif fname.endswith(".pptx"):
        return extract_text_from_pptx(uploaded_file.read())
    else:
        raise ValueError("Unsupported file type")

# ------------------ Preprocessing ------------------
def preprocess_text(text):
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return " ".join(lines)

# ------------------ Gemini Requirement Extraction ------------------
def call_gemini_extract(brd_text):
    """
    Sends the BRD text to Gemini LLM to extract structured requirements JSON.
    """
    prompt = f"""
You are an expert at analyzing BRDs and extracting structured system requirements.

Input BRD text:
----
{brd_text}
----

Return a JSON object ONLY (no extra text) with the following keys:
- title
- summary
- requirements
- components
- integrations
- data
- non_functional
- cloud_preference
- constraints

Ensure the JSON is valid and parseable.
"""
    response = genai.chat.create(
        model="gemini-2.5-flash",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    text = response.last.response  # this is the text output from Gemini


    # Parse JSON safely
    try:
        return json.loads(text)
    except:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        else:
            raise ValueError("Failed to parse JSON from Gemini response.")

# ------------------ Validation ------------------
def validate_requirements_json(req_json):
    if "components" not in req_json or not req_json["components"]:
        req_json["components"] = ["unspecified"]
    if "title" not in req_json or not req_json["title"]:
        req_json["title"] = "Project"
    if "cloud_preference" not in req_json or not req_json["cloud_preference"]:
        req_json["cloud_preference"] = "any"
    return req_json

# ------------------ Cloud Prompt Generation ------------------
def generate_cloud_prompt(extracted_json):
    title = extracted_json.get("title","Project")
    summary = extracted_json.get("summary","")
    components = extracted_json.get("components",[])
    integrations = extracted_json.get("integrations",[])
    data = extracted_json.get("data",[])
    non_func = extracted_json.get("non_functional",[])
    cloud = extracted_json.get("cloud_preference","any")
    constraints = extracted_json.get("constraints",[])

    prompt = f"""
Design a cloud-native architecture for the project "{title}":

Summary:
{summary}

The system consists of components: {', '.join(components) if components else '-'}

It integrates with: {', '.join(integrations) if integrations else '-'}

Data storage and processing includes: {', '.join(data) if data else '-'}

Non-functional requirements include: {', '.join(non_func) if non_func else '-'}

Cloud preference: {cloud}

Constraints: {', '.join(constraints) if constraints else '-'}

Describe the architecture in a narrative, easy-to-read style.
Include:
- Frontend, backend, integrations
- Data flows and event-driven design if applicable
- Security, monitoring, disaster recovery
- Business operations supported (if mentioned)
"""
    return prompt.strip()

# ------------------ Streamlit App ------------------
st.title("BRD → Descriptive Cloud Architecture (Gemini POC)")

uploaded_file = st.file_uploader("Upload BRD (PDF/DOCX/TXT/ppt)", type=["pdf","docx","txt","pptx"])
if uploaded_file:
    try:
        raw_text = extract_text(uploaded_file)
        st.subheader("Extracted Text Preview")
        with st.expander("Show full extracted text"):
            st.write(raw_text)

        clean_text = preprocess_text(raw_text)

        if st.button("Generate Cloud Architecture Prompt"):
            with st.spinner("Analyzing BRD with Gemini..."):
                requirements_json = call_gemini_extract(clean_text)
                requirements_json = validate_requirements_json(requirements_json)

                st.subheader("Extracted Requirements (JSON)")
                st.json(requirements_json)

                cloud_prompt = generate_cloud_prompt(requirements_json)
                st.subheader("Descriptive Cloud Architecture Prompt")
                st.code(cloud_prompt)

    except Exception as e:
        st.error(f"Error: {e}")
