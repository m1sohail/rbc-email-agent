from langfuse import Langfuse
from dotenv import load_dotenv
import os

#Load environment variables from .env file
load_dotenv()
    
# Initialize Langfuse
base_langfuse = Langfuse(
    public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
    secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
    host=os.environ.get("LANGFUSE_HOST"),
)