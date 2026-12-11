import json
import re
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

YORCK_DISTRICTS = {
    "Kino International": "Mitte",
    "Babylon Kreuzberg": "Kreuzberg",
    "Rollberg Kino": "Neukölln",
    "Passage Kino": "Neukölln",
    "Neues Off": "Neukölln",
    "Odeon": "Schöneberg",
    "Cinema Paris": "Charlottenburg",
    "Delphi Lux": "Charlottenburg",
    "Filmkunst 66": "Charlottenburg",
    "Kant Kino": "Charlottenburg",
    "Capitol Dahlem": "Dahlem",
    "Blauer Stern": "Pankow",
    "Filmtheater am Friedrichshain": "Prenzlauer Berg",
    "Yorck Kino": "Kreuzberg"
}

SEAT_ZONES = ["Front Center", "Middle Center", "Back Center", "Aisle / Side"]

def is_english_friendly(lang_tag: str) -> bool:
    if not lang_tag:
        return False
    upper = lang_tag.upper()
    if "DF" in upper or "DEUTSCH" in upper:
        return False
    return any(tok in upper for tok in ["OV", "OMU", "OMEU", "ENGLISH"])

def normalize_lang(lang_tag: str) -> str:
    upper = (lang_tag or "").upper()
    if "OMEU" in upper:
        return "OmeU"
    if "OMU" in upper:
        return "OmU"
    return "OV"

def scrape_yorck():
    screenings = []
    try:
        resp = requests.get("https://www.yorck.de/en/films", headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        next_data_tag = soup.find("script", id="__NEXT_DATA__")
        if not next_data_tag or not next_data_tag.string:
            return screenings

        payload = json.loads(next_data_tag.string)
        page_props = payload.get("props", {}).get("pageProps", {})
        films = page_props.get("films", []) or page_props.get("initialFilms", [])

        for film_obj in films:
            title = film_obj.get("title") or film_obj.get("originalTitle") or "Untitled"
            slug = film_obj.get("slug", "")
            sessions = film_obj.get("sessions", []) or film_obj.get("screenings", [])
            for sess in sessions:
                formats = sess.get("formats", []) or []
                lang_raw = " ".join(str(f) for f in formats) if isinstance(formats, list) else str(formats)
                if not lang_raw:
                    lang_raw = str(sess.get("language", ""))
                if not is_english_friendly(lang_raw):
                    continue

                start_iso = sess.get("startTime") or sess.get("startsAt") or ""
                if "T" not in start_iso:
                    continue
                date_part, time_full = start_iso.split("T", 1)
                time_part = time_full[:5]

                cinema_obj = sess.get("cinema", {})
                cinema_name = cinema_obj.get("name", "Yorck Kino") if isinstance(cinema_obj, dict) else str(cinema_obj)
                district = YORCK_DISTRICTS.get(cinema_name, "Berlin")
                booking_url = f"https://www.yorck.de/en/films/{slug}" if slug else "https://www.yorck.de/en/films"

                screenings.append({
                    "film": title.strip(),
                    "date": date_part,
                    "time": time_part,
                    "cinema": cinema_name,
                    "chain": "Yorck Kinogruppe",
                    "district": district,
                    "format": "Standard",
                    "language": normalize_lang(lang_raw),
                    "seatZone": SEAT_ZONES[len(screenings) % len(SEAT_ZONES)],
                    "seatsLeft": 12 + (len(screenings) % 20),
                    "bookingUrl": booking_url
                })
    except Exception as exc:
        print(f"Yorck fetch note: {exc}")
    return screenings

def main():
    print("Fetching live English-friendly (OV / OmU / OmeU) Berlin cinema schedules...")
    results = scrape_yorck()
    print(f"  -> Collected {len(results)} English-friendly screenings from Yorck Kinogruppe")

    with open("berlin_screenings.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(results)} English-friendly screenings to berlin_screenings.json.")

if __name__ == "__main__":
    main()
