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
from google import genai
import pptx
from dotenv import load_dotenv

# ------------------ Load environment variables ------------------
load_dotenv()
api_key = os.getenv("GEN_API_KEY")

# ------------------ Initialize Google GenAI Client ------------------
client = genai.Client(api_key=api_key)

def get_ai_response(prompt):
    """Call Gemini model and return text response"""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    return response.text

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
    prompt = f"""
You are a cloud architect. Based on the BRD below, describe the cloud-native architecture in 3 points:
1. Frontend & Backend architecture
2. Data storage & streaming
3. Security, monitoring, disaster recovery, and business flows

BRD:
{brd_text}

Return a JSON object ONLY with the keys: title, summary, requirements, components, integrations, data, non_functional, cloud_preference, constraints, business_flows
"""
    text = get_ai_response(prompt)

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
    for key in ["components", "integrations", "data", "non_functional", "constraints", "business_flows"]:
        if key not in req_json or not req_json[key]:
            req_json[key] = ["unspecified"]
    if "title" not in req_json or not req_json["title"]:
        req_json["title"] = "Project"
    if "cloud_preference" not in req_json or not req_json["cloud_preference"]:
        req_json["cloud_preference"] = "any"
    if "summary" not in req_json:
        req_json["summary"] = ""
    return req_json

def map_to_cloud_icon(component):
    mapping = {
        "React": "React.js (frontend)",
        "Angular": "Angular (frontend)",
        "Vue": "Vue.js (frontend)",
        "Node.js": "Node.js (backend)",
        "Python": "Python backend",
        "Java": "Java backend",
        "AWS": "AWS Cloud",
        "Azure": "Azure Cloud",
        "GCP": "GCP Cloud",
        "RDS": "Amazon RDS",
        "S3": "Amazon S3",
        "Redshift": "Amazon Redshift",
        "Kafka": "Amazon MSK (Kafka)",
        "Cognito": "AWS Cognito",
        "CloudWatch": "AWS CloudWatch",
        "WAF": "AWS WAF"
    }
    return mapping.get(component, component)

# ------------------ Cloud Prompt Generation ------------------
def generate_cloud_prompt(extracted_json):
    title = extracted_json.get("title","Project")
    summary = extracted_json.get("summary","")
    components = [map_to_cloud_icon(c) for c in extracted_json.get("components",[])]
    integrations = [map_to_cloud_icon(i) for i in extracted_json.get("integrations",[])]
    data = [map_to_cloud_icon(d) for d in extracted_json.get("data",[])]
    non_func = extracted_json.get("non_functional",[])
    cloud = extracted_json.get("cloud_preference","any")
    constraints = extracted_json.get("constraints",[])
    business_flows = extracted_json.get("business_flows",[])

    prompt = f"""
Design a **cloud-native architecture diagram** for the project "{title}":

Summary:
{summary}

Components: {', '.join(components)}
Integrations: {', '.join(integrations)}
Data Stores & Streams: {', '.join(data)}
Non-functional Requirements: {', '.join(non_func)}
Cloud Preference: {cloud}
Constraints: {', '.join(constraints)}
Business Flows: {', '.join(business_flows)}

Include:
- Frontend, Backend, Integrations
- Data flows and event-driven design if applicable
- Security, monitoring, disaster recovery
- Business operations supported
- Use cloud-native icons for AWS/GCP/Azure components
"""
    return prompt.strip()

# ------------------ Streamlit App ------------------
st.title("BRD → Auto Cloud Architecture Prompt Generator")

uploaded_file = st.file_uploader("Upload BRD (PDF/DOCX/TXT/PPTX)", type=["pdf","docx","txt","pptx"])
if uploaded_file:
    try:
        raw_text = extract_text(uploaded_file)
        st.subheader("Extracted Text Preview")
        with st.expander("Show full extracted text"):
            st.write(raw_text)

        clean_text = preprocess_text(raw_text)

        if st.button("Analyze & Generate Cloud Architecture Prompt"):
            with st.spinner("Analyzing BRD with Gemini..."):
                requirements_json = call_gemini_extract(clean_text)
                requirements_json = validate_requirements_json(requirements_json)

                st.subheader("Extracted Requirements (JSON)")
                st.json(requirements_json)

                cloud_prompt = generate_cloud_prompt(requirements_json)
                st.subheader("Descriptive Cloud Architecture Prompt")
                st.code(cloud_prompt)

                # Download button
                st.download_button(
                    label="Download Cloud Architecture Prompt",
                    data=cloud_prompt,
                    file_name=f"{requirements_json.get('title','project')}_cloud_prompt.txt",
                    mime="text/plain"
                )

    except Exception as e:
        st.error(f"Error: {e}")
