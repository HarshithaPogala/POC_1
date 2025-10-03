import os
from dotenv import load_dotenv
from google import genai
load_dotenv()
genai.api_key = os.getenv("GEN_API_KEY")  # set your Gemini API key
model=genai.GenerativeModel("gemini-2.5-flash")
response = model.generate_content(
    
    prompt="Hello, test!",
    temperature=0.2,
    max_output_tokens=200
)


print(response.text)
