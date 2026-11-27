"""Buat konfigurasi lokal untuk Docker tanpa menimpa konfigurasi pengguna."""
from pathlib import Path
from secrets import token_hex

path = Path(__file__).resolve().with_name(".env")
try:
    with path.open("x", encoding="utf-8") as f:
        f.write(f"RASA_DB_PASSWORD={token_hex(24)}\nJWT_SECRET={token_hex(48)}\n")
    print("Konfigurasi .env siap.")
except FileExistsError:
    print("Konfigurasi .env sudah ada.")
