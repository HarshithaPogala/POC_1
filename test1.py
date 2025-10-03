import os
from dotenv import load_dotenv
from google import genai

# Load environment variables
load_dotenv()
api_key = os.getenv("GEN_API_KEY")

# Initialize client
client = genai.Client(api_key=api_key)

# Generate content
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Hello I am Harshitha",  # prompt text
  
)

print(response.text)
