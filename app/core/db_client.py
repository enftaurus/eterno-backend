from supabase import create_client, Client
from core.config import settings

def get_db():
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)  