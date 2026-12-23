"""Build a local, private website catalog from the user's survival archives."""

import argparse
import concurrent.futures
import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parent
ARCHIVES = [
    ("medical", "Medical", "Medical.zip"),
    ("food-water-1", "Food and Water Part 1", "Food and Water Part 1.zip"),
    ("food-water-2", "Food and Water Part 2", "Food and Water Part 2.zip"),
    ("construction", "Construction and Shelter", "Construction and Shelter.zip"),
    ("field", "Field Manuals & Military Handbooks", "Field Manuals & Military Handbooks.zip"),
    ("smuggling", "Smuggling, Caching and Scrounging", "Smuggling, Caching and Scrounging.zip"),
]

CATEGORIES = [
    {"id": "medical", "name": "Medical & first aid", "short": "Medical", "icon": "medical",
     "description": "First aid, community health, and medical reference."},
    {"id": "food", "name": "Food & cooking", "short": "Food", "icon": "food",
     "description": "Cooking, food storage, preservation, and nutrition."},
    {"id": "water", "name": "Water & sanitation", "short": "Water", "icon": "water",
     "description": "Drinking water, treatment, sanitation, and hygiene."},
    {"id": "shelter", "name": "Shelter & construction", "short": "Shelter", "icon": "shelter",
     "description": "Shelter, camp setup, construction, and emergency planning."},
    {"id": "field", "name": "Field & navigation", "short": "Field", "icon": "field",
     "description": "Maps, navigation, civilian preparedness, and field references."},
    {"id": "outdoors", "name": "Gear & outdoors", "short": "Outdoors", "icon": "outdoors",
     "description": "Fishing, wildlife, tools, outdoor equipment, and practical gear."},
]

SECTION_DESCRIPTIONS = {
    "dental": "Dental care reference material for field and community settings.",
    "drugs": "A reference on essential medicines and pharmaceutical information.",
    "female medicine": "Reference material for women's health and maternity care.",
    "first aid and combat medicine": "First-aid and casualty-care reference material.",
    "full guides": "A broader medical or field reference for emergency preparedness.",
    "ews": "A chapter from the Emergency War Surgery reference series.",
    "ships captain's medical guide": "A section from the Ship Captain's Medical Guide.",
    "general medicine": "General health and community medicine reference material.",
    "natural medicine": "Historical and reference material on plants and traditional remedies.",
    "pediatric surgery and medicine": "A chapter from a pediatric care and surgery reference series.",
    "poison, radiation and biological": "Reference material on poisoning, radiation, and biological hazards.",
    "preventative and plans": "Preventive health, sanitation, and emergency-planning references.",
    "surgery": "A chapter from a surgical reference collection; intended for trained professionals.",
    "alcohol": "Reference material on home brewing and winemaking.",
    "cooking": "Recipes, cooking methods, and food-preparation references.",
    "emergency food prep": "A text installment from an emergency food-preparation collection.",
    "finding food": "References on sourcing food and identifying edible plants.",
    "fishing": "Practical references on fishing and fishing equipment.",
    "hunting and trapping": "Outdoor and wildlife reference material.",
    "implements": "Practical outdoor tools, equipment, and field implements.",
    "livestock": "Reference material on livestock and small-scale animal husbandry.",
    "storage, sanitation and preparation": "Food storage, preservation, sanitation, and emergency preparation.",
    "water treatment & storage": "Drinking-water treatment, storage, filtration, and emergency water supplies.",
    "food preservation": "Canning, drying, curing, and other food-preservation references.",
    "food storage": "Food storage, shelf life, pantry planning, and emergency supplies.",
    "sanitation & food safety": "Sanitation, hygiene, and safer food handling.",
    "nutrition": "Nutrition, dietary needs, and emergency food planning.",
    "infant & emergency food": "Emergency food and nutrition references for infants and young children.",
    "emergency food & supplies": "Emergency food supplies and practical preparation references.",
    "emergency cooking": "Field cooking and emergency meal preparation.",
    "recipes & cookbooks": "Recipes, cookbooks, and practical cooking references.",
    "above ground shelter": "References and plans for aboveground shelters and small buildings.",
    "advanced shelter": "A reference for more advanced shelter design and construction.",
    "camp and outdoors construction": "Camp construction, tents, and outdoor shelter references.",
    "fallout shelter": "Historical fallout-shelter plans and civil-defense references.",
    "farm buildings": "Reference plans and information for practical farm buildings.",
    "greenhouse": "Planning and building references for greenhouses.",
    "shelter basics": "Basic shelter design, camping, and emergency shelter information.",
    "shelter operations": "Sanitation, operations, and management references for shelters.",
    "storage": "References on storage spaces and practical construction.",
    "underground shelter": "References and plans for belowground shelter construction.",
    "dealing with the military": "Civilian preparedness and continuity-of-government references.",
    "nuclear biological chemical": "Protective references for chemical, biological, and radiological hazards.",
    "terrain and maps": "Field references on terrain, maps, direction, and navigation.",
}

TITLE_OVERRIDES = {
    "en_dent_2011_entirebook": "Where There Is No Dentist",
    "en_midw_2011_full_book": "A Book for Midwives",
    "medical_-_emergency_childbirth": "Emergency Childbirth",
    "aidmans_medical_guide_fm_8-36": "Aidman's Medical Guide (FM 8-36)",
    "bandage": "Bandaging and Splinting",
    "cpr": "CPR",
    "first-aid-for-soldiers": "First Aid for Soldiers",
    "first_aid_for_soldiers_fm_21-11": "First Aid for Soldiers (FM 21-11)",
    "fm2111": "First Aid for Soldiers (FM 21-11)",
    "fm4-25.11": "First Aid (FM 4-25.11)",
    "is0871 - combat lifesaver course-  student self-study": "Combat Lifesaver Course: Student Self-Study",
    "medicalnbcbattlebook": "Medical NBC Battlebook",
    "en_hcwb_2000_whole_book": "Helping Children Who Are Blind",
    "en_hcwd_2004_full_book": "Helping Children Who Are Deaf",
    "ehb_sanitation_en_watermark": "Emergency Health Bulletin: Sanitation",
    "ehb_water_en_watermark": "Emergency Health Bulletin: Water",
    "medical_-_home_remedies": "Home Remedies",
    "medical_-_safeburialpractices": "Safe Burial Practices",
    "medical_-_isolation_planning": "Medical Isolation Planning",
    "medical_-_cholera": "Cholera",
    "emergency_war_surgery-nato": "Emergency War Surgery (NATO)",
    "ewsh": "Emergency War Surgery Handbook",
    "tableofcontents": "Table of Contents",
    "frontmatternew": "Front Matter",
    "pedsfrontend leavenew": "Pediatric Reference: Front Matter",
    "abbrevsandacros": "Abbreviations and Acronyms",
    "californiamexica00haffiala": "California Mexican-Spanish Cookbook",
    "cloudcitycookboo00nash": "Cloud City Cookbook",
    "geneseevalleycoo00mumf": "The Genesee Valley Cookbook",
    "kentoncookbook00kent": "The Kenton Cookbook",
    "mostforyourmoney00browrich": "Most for Your Money Cookbook",
    "vegetariancookbo00fult": "Vegetarian Cookbook",
    "prattfoodco1674416744": "Practical Pointers on the Care of Livestock and Poultry",
    "f_web": "Food and Water in an Emergency (FEMA)",
    "arc_-_food_and_water_in_emergency": "Food and Water in an Emergency (American Red Cross)",
    "food and water in an emergency": "Food and Water in an Emergency",
    "foodfaqwhole": "Prudent Food Storage: Questions and Answers",
    "foodshelf": "Food Shelf Life Recommendations",
    "foodstorage1year": "One-Year Basic Food Storage Plan",
    "mrefaq": "Meals Ready to Eat (MRE) FAQ",
    "mreinfo": "MRE Information",
    "waterfaq": "Water Treatment FAQ",
    "naturobs": "Nature Observation and Wildlife Tracking",
    "solarbox": "Solar Box Cooker",
    "water_proof_matches": "Waterproof Matches",
    "sheltr01": "Outside Concrete Family Shelter",
    "sheltr02": "Aboveground Home Shelter",
    "sheltr03": "Basement Corner: Modified Ceiling Shelter",
    "sheltr05": "Basement Concrete Block Shelter",
    "sheltr06": "Tilt-Up Storage Unit Basement Shelter",
    "sheltr07": "Basement Lean-To Shelter",
    "psd_f-61-2": "Fallout Shelter: PSD F-61-2",
    "sheltertypes": "Types of Wilderness Shelters",
    "shelteringfacts": "Facts About Sheltering in Place",
    "shelter in place": "Shelter in Place",
    "shelter & making camp": "Shelter & Making Camp",
    "shelterdoors": "Shelter Doors",
    "twtent1": "Tent Pattern Diagram 1",
    "twtent2": "Tent Pattern Diagram 2",
    "patern1": "Tent Pattern 1",
    "patern2": "Tent Pattern 2",
    "patern3": "Tent Pattern 3",
    "patern4": "Tent Pattern 4",
    "fm 3-25-26_mapreading_navigation": "Map Reading and Navigation (FM 3-25.26)",
    "terrain-maps-and-direction": "Terrain, Maps, and Direction",
    "etl 1110-3-498 cbr_shelters": "Collective Protection Shelters: CBR Design",
    "fm 3-7 nbc field handbook": "NBC Field Handbook (FM 3-7)",
    "radiological defense": "Radiological Defense",
    "continuity": "Continuity of Operations Planning",
    "falsearrest": "False Arrest",
    "localorganizationforcivilianprotection-1941": "Local Organization for Civilian Protection (1941)",
    "national security emergencies": "National Security Emergencies",
    "state-local-continuity-guide(cpg1-10)": "State and Local Continuity of Government Guide",
}

SURGERY_TITLES = {
    1: "Introduction to Surgery", 2: "Surgical Practice and Preparation",
    3: "Controlling Bleeding", 4: "Operating Theatre Equipment", 5: "Abscesses",
    6: "Chest and Pleural Infections", 7: "Pyomyositis and Muscle Abscesses",
    8: "Hand Infections", 9: "Preparing Patients for Surgery", 10: "Acute Abdomen",
    11: "Stomach and Duodenum", 12: "Appendicitis", 13: "Gallbladder and Pancreas",
    14: "Abdominal Hernias", 15: "Women's Health", 16: "Pregnancy Complications",
    50: "Introduction to Trauma Care", 51: "Severe Injuries", 52: "Airway",
    53: "Shock", 54: "Wounds", 55: "Injuries", 56: "Amputation", 57: "Skin",
    58: "Burns", 59: "Atomic Trauma", 60: "Eye Injuries", 61: "Face Injuries",
    62: "Maxillofacial Injuries", 63: "Head Injuries", 64: "Spine Injuries",
    65: "Thorax Injuries", 66: "Abdominal Injuries", 67: "Kidney Injuries",
    68: "Urinary Injuries", 69: "Bone Injuries", 70: "Plaster and Immobilization",
    71: "Shoulder and Upper Arm", 72: "Elbow", 73: "Forearm", 74: "Wrist",
    75: "Hand", 76: "Pelvis", 77: "Hip", 78: "Femur", 79: "Knee",
    80: "Tibia and Lower Leg", 81: "Tibia and Lower Leg", 82: "Ankle", 83: "Foot",
}

EWS_TITLES = {
    1: "Effects of Weapons on Injuries", 2: "Levels of Care", 3: "Triage",
    4: "Aeromedical Evacuation", 5: "Airway and Breathing", 6: "Hemorrhage Control",
    7: "Shock and Resuscitation", 8: "Vascular Access", 9: "Anesthesia",
    10: "Infections", 11: "Critical Care", 12: "Damage Control", 13: "Face and Neck Injuries",
    14: "Ocular Injuries", 15: "Head Injuries", 16: "Thoracic Injuries",
    17: "Abdominal Injuries", 18: "Genitourinary Injuries", 19: "Obstetrics and Gynecology",
    20: "Spinal Wounds and Injuries", 21: "Pelvic Injuries", 22: "Soft-Tissue Injuries",
    23: "Extremity Fractures", 24: "Open-Joint Injuries", 25: "Amputations",
    26: "Injuries to Hands and Feet", 27: "Vascular Injuries", 28: "Burn Injuries",
    29: "Environmental Injuries", 30: "Radiation Injuries", 32: "Chemical Injuries",
    33: "Pediatric Care", 34: "Care of Enemy Prisoners of War",
}

PEDIATRIC_TITLES = {
    1: "Basic Pediatric Care", 2: "Anesthesia", 3: "Vascular Access",
    4: "Mechanical Ventilation", 5: "Transfusions", 6: "Hemodynamics",
    7: "Intracranial Pressure", 8: "Airway Emergencies", 9: "Burns",
    10: "Neurosurgery", 11: "Ophthalmology", 12: "Dentistry", 13: "Face and Neck",
    14: "Orthopedics", 15: "Thoracic Surgery", 16: "Vascular Surgery",
    17: "Abdominal Wall", 18: "Gastrointestinal Tract", 19: "Hepatobiliary",
    20: "Pancreas and Spleen", 21: "Genitourinary Tract", 22: "Fluid Management",
    23: "Nursing", 24: "Respiratory Emergencies", 25: "Surgical Emergencies",
    26: "Care of the Newborn", 27: "Cardiology", 28: "Gastroenterology",
    29: "Infectious Diseases", 30: "Endocrinology", 31: "Neurology",
    32: "Hematology", 33: "Nephrology", 34: "Dermatology", 35: "Nutrition",
    36: "Bites and Stings", 37: "Heat and Cold", 38: "Chemical, Biological, Radiological and Nuclear Care",
    39: "Pharmacology",
}

FEATURED = {
    "where_there_is_no_doctor": ("A widely used community-health reference for settings where professional care is difficult to reach.", 1),
    "where_there_is_no_dentist": ("A practical dental-health reference for communities without easy access to a dentist.", 8),
    "first_aid_for_soldiers_fm_21-11": ("A field reference covering basic first aid and casualty care.", 2),
    "food and water in an emergency": ("A compact reference on preparing food and drinking water for an emergency.", 3),
    "arc_-_food_and_water_in_emergency": ("A compact emergency reference from the American Red Cross.", 7),
    "water_purification": ("A reference on drinking-water purification and treatment.", 4),
    "water_-_water_treatment": ("A reference on water treatment and safer drinking water.", 12),
    "shelter & making camp": ("A field reference on shelters and making camp.", 5),
    "fm 3-25-26_mapreading_navigation": ("A field manual on map reading, terrain, and navigation.", 6),
    "basic fishing": ("A beginner reference on fishing and basic equipment.", 10),
    "food storage": ("A reference on organizing and storing food for emergencies.", 9),
    "shelteringfacts": ("A short overview of what sheltering in place means.", 11),
}

SUBTITLE_OVERRIDES = {
    "where_there_is_no_doctor": "A Village Health Care Handbook",
    "en_midw_2011_full_book": "Care for pregnancy, birth, and women's health",
}

SERIES_NAMES = {
    "ews": "Emergency War Surgery",
    "pediatric": "Pediatric Surgery and Medicine",
    "ship": "Ship Captain's Medical Guide",
    "surgery": "Primary Surgery",
    "trauma": "Primary Trauma Care",
    "doctor": "Where There Is No Doctor",
    "food-prep": "Emergency Food Preparation",
    "field-cooking": "Field Cooking Nutrition",
    "herbs": "Culinary Herbs",
    "family-food": "Family Food Security",
    "packable-food": "Storable and Packable Foods",
    "meat-preserving": "Survival Meat Preserving",
    "shelter-plans": "Home Fallout Shelter Plans",
}

EXCLUDED_FIELD = {
    "fm_3-9_milchemical_bio_agentscompounds.pdf",
    "fm 34 nbc protection.pdf",
    "afdd 2-5-3 psychological operations.pdf",
    "ar350-30_survival_evasion_resistance_escape.pdf",
    "assymetrical conflict.pdf",
    "expeditionary-maneuver-warware.pdf",
    "fm3-06_urban_combat.pdf",
    "fmi 3-07.22 counterinsurgency operations.pdf",
    "rangerhandbook.pdf",
    "urban guerilla.pdf",
    "us army camouflage.pdf",
    "usarmy-internmentresettlement.pdf",
    "prepare_4police_state.pdf",
}

EXCLUDED_FOOD = {
    "01_homemade_traps_and_snares.pdf",
    "ten-best-traps.pdf",
    "camp life in the woods and the tricks of trapping.pdf",
    "camplifeinthewoods.pdf",
}

EXCLUDED_MEDICAL = {"chp31biowarfareagents.pdf"}

TEXT_FORMATS = {".txt"}
VIEWABLE_FORMATS = {".pdf", ".txt", ".jpg", ".jpeg", ".gif", ".png", ".webp"}
MAIN_FORMATS = {".pdf", ".txt", ".doc", ".docx", ".rtf", ".htm", ".html"}
ARCHIVE_FORMATS = {".zip", ".rar"}
STOP_WORDS = set("""
a an and are as at be been being but by can could did do does for from had has have he her here him his
how i if in into is it its may might more most no not of on or our out so some than that the their them
then there these they this those to too up us was we were what when where which who will with would you
your about after also before between each every first just like many much must new one only other over page
pages same should such than through under very well while within without chapter contents section table
figure figures information reference guide manual book part use used using include included
""".split())


def slug(value):
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return value or "document"


def key(value):
    return re.sub(r"\s+", " ", value.casefold().replace("_", " ")).strip()


def clean_pdf_line(value):
    value = unicodedata.normalize("NFKC", str(value or ""))
    value = value.replace("\ufb00", "ff").replace("\ufb01", "fi").replace("\ufb02", "fl")
    value = value.replace("\ufb03", "ffi").replace("\ufb04", "ffl").replace("\u00ad", "")
    value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", value)
    return " ".join(value.split()).strip(" -_")


def candidate_line(value):
    value = clean_pdf_line(value)
    lower = value.casefold()
    if len(value) < 5 or len(value) > 100 or len(value.split()) > 14:
        return False
    if not re.search(r"[A-Za-z]{3}", value) or len(re.findall(r"[A-Za-z]", value)) < len(value) * 0.45:
        return False
    if any(word in lower for word in ("copyright", "all rights reserved", "www.", "http", "isbn", "printed in",
                                      "distribution restriction", "approved for public", "table of contents",
                                      "contents", "preface", "index", "appendix", "back to listing",
                                      "microsoft word", "homepage", "headquarters", "department of",
                                      "introduction", "references", "acknowledgments", "foreword")):
        return False
    if lower.startswith(("by ", "with an introduction", "author of", "chapter ", "page ", "figure ", "note ",
                         "this ", "the following", "you ", "when ", "if ", "how to ")):
        return False
    if re.search(r"\.(pdf|tmp)$", lower) or re.search(r"\b(?:edn|edition)\b.*\d", lower):
        return False
    if re.search(r"(?:document|final|frontmatter|burninjury|chp\d+)[\s_-]*\d*$", lower):
        return False
    if re.fullmatch(r"[a-z]+(?:final|new)\d*", lower):
        return False
    if any(word in lower for word in ("unfortunately", "because of", "the following", "this is", "it is",
                                      "you can", "you should", "in order to", "for more information", "please",
                                      "labor is", "and other")):
        return False
    if not value[0].isupper() and not value[0].isdigit():
        return False
    if "*" in value or value.startswith(("1)", "2)", "3)", "I ", "II ")):
        return False
    if value.endswith((".", ":", ";")) and not value.endswith("..."):
        return False
    return True


def normalize_subtitle(value):
    value = clean_pdf_line(value)
    if value.isupper() and len(value.split()) > 1:
        words = value.title().split()
        acronyms = {"Cpr": "CPR", "Nbc": "NBC", "Fema": "FEMA", "Us": "US", "Mre": "MRE", "Pdf": "PDF"}
        value = " ".join(acronyms.get(word, word) for word in words)
    return value


def pdf_cover(document):
    candidates = []
    for page_number in range(min(4, len(document))):
        try:
            page = document[page_number]
            blocks = page.get_text("dict").get("blocks", [])
        except Exception:
            continue
        for block in blocks:
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                text = clean_pdf_line(" ".join(span.get("text", "") for span in spans))
                if not candidate_line(text):
                    continue
                size = max((span.get("size", 0) for span in spans), default=0)
                if size < 10:
                    continue
                box = line.get("bbox", [0, 0, 0, 0])
                y = box[1] / max(page.rect.height, 1)
                if y > 0.65:
                    continue
                candidates.append({"text": text, "size": size, "page": page_number, "y": y})
    if not candidates:
        return {"heading": None, "subtitle": None}
    first = [item for item in candidates if item["page"] == 0]
    if not first:
        possible = [item["page"] for item in candidates]
        if not possible:
            return {"heading": None, "subtitle": None}
        cover_page = min(possible, key=lambda number: (-max(item["size"] for item in candidates if item["page"] == number), number))
        first = [item for item in candidates if item["page"] == cover_page]
        if max(item["size"] for item in first) < 14:
            return {"heading": None, "subtitle": None}
    largest = max(item["size"] for item in first)
    headings = [item for item in first if item["size"] >= largest * 0.83 and item["size"] >= 12]
    heading = headings[0]["text"] if headings else None
    subtitle = None
    if largest < 14:
        return {"heading": heading, "subtitle": None}
    for item in first:
        if item["text"] == heading or item["y"] > 0.42 or item["size"] >= largest * 0.95:
            continue
        if headings and abs(item["y"] - headings[0]["y"]) > 0.22:
            continue
        if item["size"] >= 10 and item["size"] <= largest * 0.85 and len(item["text"]) >= 8:
            subtitle = item["text"]
            break
    if not subtitle and len(first) >= 2:
        for position, item in enumerate(first[:-1]):
            following = first[position + 1]
            if item["y"] < 0.35 and following["y"] < 0.42 and abs(item["size"] - following["size"]) <= 1:
                if item["text"].endswith((",", "&", "-")) or following["text"].casefold().startswith(("and ", "of ", "for ", "to ", "in ", "with ")):
                    combined = clean_pdf_line(item["text"] + " " + following["text"])
                    if candidate_line(combined):
                        subtitle = combined
                        break
    return {"heading": heading, "subtitle": normalize_subtitle(subtitle) if subtitle else None}


def pdf_outline(document):
    outline = []
    try:
        entries = document.get_toc()
    except Exception:
        entries = []
    for entry in entries:
        if len(entry) < 3 or entry[2] < 1:
            continue
        title = clean_pdf_line(entry[1])
        if not candidate_line(title) or title.casefold() in {"contents", "index", "preface", "back to listing"}:
            continue
        if title not in [item["title"] for item in outline]:
            outline.append({"title": title, "page": entry[2]})
        if len(outline) >= 6:
            break
    return outline


def override(mapping, stem):
    normalized = key(stem)
    if normalized in mapping:
        return mapping[normalized]
    if stem.casefold() in mapping:
        return mapping[stem.casefold()]
    return None


def title_from_filename(filename):
    stem = Path(filename).stem
    replacement = override(TITLE_OVERRIDES, stem)
    if replacement:
        return replacement
    if stem.lower().startswith("wtind supplemental"):
        return "Where There Is No Doctor: Supplement " + stem.rsplit(" ", 1)[-1]
    if stem.startswith("mcga-shs_capt_guide_"):
        chapter = stem.rsplit("_", 1)[-1]
        if chapter == "annex":
            return "Ship Captain's Medical Guide: Annex"
        chapter = chapter.removeprefix("chap")
        return f"Ship Captain's Medical Guide: Chapter {chapter}"
    if stem.startswith("Appendix") and stem.removeprefix("Appendix").isdigit():
        return "Appendix " + stem.removeprefix("Appendix")
    if re.match(r"^ch-\d", stem, re.I):
        number = int(re.search(r"\d+", stem).group())
        if number in SURGERY_TITLES:
            return f"Chapter {number}: {SURGERY_TITLES[number]}"
    if stem.lower().startswith("chp"):
        match = re.match(r"Chp(\d+)", stem, re.I)
        if match and int(match.group(1)) in EWS_TITLES:
            number = int(match.group(1))
            return f"Chapter {number}: {EWS_TITLES[number]}"
    match = re.match(r"^(\d+)([A-Za-z].*)$", stem)
    if match and int(match.group(1)) in PEDIATRIC_TITLES:
        number = int(match.group(1))
        return f"Chapter {number}: {PEDIATRIC_TITLES[number]}"
    if stem.lower() in {"index", "envoi"}:
        return stem.title()
    if stem.lower().startswith("food_-_"):
        stem = stem[7:]
    if stem.lower().startswith("water_-_"):
        stem = stem[8:]
    if stem.lower().startswith("medical_-_"):
        stem = stem[10:]
    if stem.lower().startswith("general_-_"):
        stem = stem[10:]
    if stem.lower().startswith("us_army_cc_md"):
        match = re.match(r"us_army_cc_md(\d+)_(.*)", stem, re.I)
        if match:
            return f"Army Food Service (MD {match.group(1)}): {title_from_filename(match.group(2) + '.pdf')}"
    stem = stem.replace("_", " ").replace("-", " ")
    stem = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip(" -_")
    small = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}
    acronyms = {"fm", "fema", "mre", "nbc", "cbr", "cbrn", "us", "usa", "nato", "cpr", "pdf",
                "faq", "hhs", "arc", "etl", "md", "ehb", "ews", "pow", "gu", "gi", "icp",
                "id", "ge", "ae", "ns", "rfi", "ocd", "dod", "usace"}
    words = stem.split()
    words = [word if word.isupper() and (word.lower() in acronyms or re.fullmatch(r"[A-Z]{2,6}\d+", word)) else
             word.lower() if index and word.lower() in small else word.capitalize()
             for index, word in enumerate(words)]
    return " ".join(words) or "Untitled reference"


def member_title(filename, archive_id, sections):
    stem = Path(filename).stem
    if archive_id == "medical" and sections[-1:] == ["Surgery"] and re.match(r"^ch-\d", stem, re.I):
        return title_from_filename(filename)
    if archive_id == "medical" and sections[-1:] == ["Pediatric Surgery and Medicine"]:
        match = re.match(r"^(\d+)([A-Za-z].*)$", stem)
        if match and int(match.group(1)) in PEDIATRIC_TITLES:
            number = int(match.group(1))
            return f"Chapter {number}: {PEDIATRIC_TITLES[number]}"
    if archive_id == "medical" and "EWS" in sections and stem.lower().startswith("chp"):
        match = re.match(r"Chp(\d+)", stem, re.I)
        if match and int(match.group(1)) in EWS_TITLES:
            number = int(match.group(1))
            return f"Chapter {number}: {EWS_TITLES[number]}"
    replacement = override(TITLE_OVERRIDES, stem)
    if replacement:
        return replacement
    return title_from_filename(filename)


def series_for(archive_id, section_parts, filename):
    stem = Path(filename).stem
    section = section_parts[-1] if section_parts else ""
    if archive_id == "medical":
        if "EWS" in section_parts:
            match = re.match(r"^Chp(\d+)", stem, re.I)
            return SERIES_NAMES["ews"], int(match.group(1)) if match else None
        if "ships captain's medical guide" in section.casefold():
            match = re.search(r"chap(\d+)", stem, re.I)
            return SERIES_NAMES["ship"], int(match.group(1)) if match else None
        if section == "Pediatric Surgery and Medicine":
            match = re.match(r"^(\d+)", stem)
            return SERIES_NAMES["pediatric"], int(match.group(1)) if match else None
        if section == "Surgery":
            match = re.match(r"^ch-(\d+)", stem, re.I)
            number = int(match.group(1)) if match else None
            if number is not None:
                return (SERIES_NAMES["trauma"] if number >= 50 else SERIES_NAMES["surgery"]), number
        if stem.lower().startswith("wtind supplemental"):
            match = re.search(r"\d+", stem)
            return SERIES_NAMES["doctor"], int(match.group()) if match else None
    if archive_id in {"food-water-1", "food-water-2"}:
        if section == "Emergency Food Prep":
            match = re.search(r"\((\d+)\)", stem)
            return SERIES_NAMES["food-prep"], int(match.group(1)) if match else None
        if re.match(r"^\d*FIELDCOOKINGNUTRITION", stem, re.I):
            match = re.match(r"^(\d+)", stem)
            return SERIES_NAMES["field-cooking"], int(match.group(1)) if match else None
        if "culinary herbs" in stem.casefold():
            return SERIES_NAMES["herbs"], None
        if "family food security" in stem.casefold():
            return SERIES_NAMES["family-food"], None
        if "storable and packable foods" in stem.casefold():
            return SERIES_NAMES["packable-food"], None
        if "survival meat preserving" in stem.casefold():
            match = re.search(r"part\s*(\d+)", stem, re.I)
            return SERIES_NAMES["meat-preserving"], int(match.group(1)) if match else None
    if archive_id == "construction" and re.match(r"^sheltr\d+", stem, re.I):
        match = re.search(r"\d+", stem)
        return SERIES_NAMES["shelter-plans"], int(match.group()) if match else None
    return None, None


def section_for(archive_id, section_parts, filename):
    section = section_parts[-1] if section_parts else "General"
    if archive_id not in {"food-water-1", "food-water-2"}:
        return section
    subject = filename.casefold()
    if section == "Storage, Sanitation and Preparation":
        if any(term in subject for term in ("water", "purification", "disinfect", "rainwater", "filter", "pump", "still")):
            return "Water Treatment & Storage"
        if any(term in subject for term in ("canning", "preserv", "drying", "dehydrat", "salt", "jerky", "pemmican", "butter", "honey", "waxing")):
            return "Food Preservation"
        if any(term in subject for term in ("nutrition", "nutrient", "carbohydrate", "sodium", "gluten")):
            return "Nutrition"
        if any(term in subject for term in ("baby", "babies", "infant")):
            return "Infant & Emergency Food"
        if any(term in subject for term in ("sanitation", "safefood", "food-borne", "illness", "hygiene")):
            return "Sanitation & Food Safety"
        if any(term in subject for term in ("storage", "stock", "shelf", "pantry", "rodent", "pest", "mylar", "bucket", "flour", "grain", "wheat", "mre", "foodfaq", "storable", "packable")):
            return "Food Storage"
        return "Emergency Food & Supplies"
    if section == "Cooking":
        if any(term in subject for term in ("emergency", "fieldcooking", "field cooking")):
            return "Emergency Cooking"
        if any(term in subject for term in ("bread", "recipe", "cookbook", "cook book")):
            return "Recipes & Cookbooks"
    return section


def category_for(archive_id, section, filename):
    subject = (section + " " + filename).lower()
    if archive_id == "medical":
        if "water" in subject and any(word in subject for word in ("ehb_water", "water_en", "water treatment", "water purification")):
            return "water"
        return "medical"
    if archive_id == "construction":
        return "shelter"
    if archive_id == "field":
        return "field"
    if archive_id in {"food-water-1", "food-water-2"}:
        if (any(term in filename.lower() for term in ("water", "sanitation", "disinfect", "purification"))
                and not any(term in subject for term in (
                    "cooking", "cookbook", "waterproof", "water proof", "hot water cornbread"
                ))):
            return "water"
        if "sanitation" in section.lower() and "food" in filename.lower() and "water" not in filename.lower():
            return "food"
        if any(term in subject for term in ("fishing", "hunting and trapping", "implements", "dangerous animals", "tracking", "snakes")):
            return "outdoors"
        return "food"
    return "outdoors"


def is_excluded(archive_id, filename):
    name = filename.casefold()
    if archive_id == "smuggling":
        return True
    if archive_id == "field" and name in EXCLUDED_FIELD:
        return True
    if archive_id == "food-water-2" and name in EXCLUDED_FOOD:
        return True
    if archive_id == "medical" and name in EXCLUDED_MEDICAL:
        return True
    return False


def is_junk(parts):
    return any(part.startswith((".", "__")) or part.casefold() == "thumbs.db" for part in parts)


def safe_parts(name):
    parts = name.replace("\\", "/").split("/")
    if any(not part or part in {".", ".."} or ":" in part for part in parts):
        raise ValueError(f"Unsafe archive member: {name}")
    return parts


def describe(section, title):
    key_section = section.casefold()
    if key_section in SECTION_DESCRIPTIONS:
        return SECTION_DESCRIPTIONS[key_section]
    if "water" in title.casefold():
        return "A reference on water, sanitation, and emergency preparedness."
    return "A reference from the original survival collection."


def format_for(path):
    suffix = Path(path).suffix.lower()
    if suffix in {".htm", ".html"}:
        return "HTML"
    return suffix.removeprefix(".").upper() or "FILE"


def text_tokens(text):
    return {
        match.group().lower() for match in re.finditer(r"[a-z0-9]{2,24}", text.casefold(), re.ASCII)
        if len(match.group()) >= 3 and match.group().lower() not in STOP_WORDS
        and not match.group().isdigit()
    }


def pdf_info(path):
    pages = None
    tokens = set()
    errors = []
    heading = None
    subtitle = None
    outline = []
    try:
        with pymupdf.open(path) as document:
            pages = len(document)
            cover = pdf_cover(document)
            heading = cover["heading"]
            subtitle = cover["subtitle"]
            outline = pdf_outline(document)
            subject = clean_pdf_line(document.metadata.get("subject"))
            if subject and candidate_line(subject) and len(subject) <= 90:
                subtitle = normalize_subtitle(subject)
            metadata_title = clean_pdf_line(document.metadata.get("title"))
            if not subtitle and metadata_title and candidate_line(metadata_title) and len(metadata_title) <= 90:
                subtitle = normalize_subtitle(metadata_title)
            for position in range(pages):
                try:
                    tokens.update(text_tokens(document[position].get_text("text")))
                except Exception as error:
                    errors.append(f"page {position + 1}: {error}")
                    if len(errors) >= 3:
                        break
            if errors:
                return {"pages": pages, "text": bool(tokens), "tokens": tokens,
                        "issue": "Some PDF pages could not be read (" + "; ".join(errors) + ").",
                        "heading": heading, "subtitle": subtitle, "outline": outline}
            return {"pages": pages, "text": bool(tokens), "tokens": tokens, "issue": None,
                    "heading": heading, "subtitle": subtitle, "outline": outline}
    except Exception as error:
        return {"pages": pages, "text": bool(tokens), "tokens": tokens, "issue": f"PDF reader: {error}",
                "heading": heading, "subtitle": subtitle, "outline": outline}


def simple_text(path):
    try:
        data = path.read_bytes()
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def add_file(path, archive_id, member, source, payload):
    parts = safe_parts(member)
    if is_junk(parts):
        return None
    suffix = Path(parts[-1]).suffix.lower()
    if not suffix:
        return None
    if suffix == ".pdf" and not payload.startswith(b"%PDF"):
        return None
    stable = hashlib.sha256((archive_id + "/" + member).encode("utf-8")).hexdigest()[:12]
    filename = f"{stable}-{slug(Path(parts[-1]).stem)[:70]}{suffix}"
    target = path / "documents" / archive_id / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.stat().st_size != len(payload):
        target.write_bytes(payload)
    return {
        "path": target.relative_to(path).as_posix(),
        "name": parts[-1],
        "format": format_for(parts[-1]),
        "size": len(payload),
        "hash": hashlib.sha256(payload).hexdigest(),
        "source": source,
    }


def expand_archive(path, archive_id, name, data, tmp):
    suffix = Path(name).suffix.lower()
    destination = tmp / "expanded"
    destination.mkdir(parents=True, exist_ok=True)
    if suffix == ".zip":
        with zipfile.ZipFile(io.BytesIO(data)) as nested:
            for entry in nested.infolist():
                if entry.is_dir():
                    continue
                parts = safe_parts(entry.filename)
                if is_junk(parts):
                    continue
                target = destination.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(nested.read(entry))
    elif suffix == ".rar":
        archive = tmp / "source.rar"
        archive.write_bytes(data)
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node.js is required to extract supplementary RAR archives.")
        result = subprocess.run(
            [node, str(ROOT / "tools" / "rar.cjs"), str(archive), str(destination)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise RuntimeError(f"Could not extract {name}: {result.stderr.strip()}")
    return sorted(destination.rglob("*"))


def build_document(path, archive_id, archive_name, member, payload, tmp):
    parts = safe_parts(member)
    name = parts[-1]
    section_parts = parts[1:-1] if len(parts) > 1 else []
    section = section_for(archive_id, section_parts, name)
    original = add_file(path, archive_id, member, member, payload)
    if not original:
        return None
    suffix = Path(name).suffix.lower()
    files = []
    main = original if suffix not in ARCHIVE_FORMATS else None
    tokens = set()
    if suffix in ARCHIVE_FORMATS:
        for nested_path in expand_archive(path, archive_id, name, payload, tmp):
            if not nested_path.is_file():
                continue
            nested = nested_path.relative_to(tmp / "expanded").as_posix()
            if is_junk(safe_parts(nested)):
                continue
            nested_suffix = nested_path.suffix.lower()
            if nested_suffix not in MAIN_FORMATS and nested_suffix not in {".jpg", ".jpeg", ".gif", ".png", ".webp"}:
                continue
            nested_payload = nested_path.read_bytes()
            nested_file = add_file(path, archive_id, member + "/" + nested, member + "/" + nested, nested_payload)
            if not nested_file:
                continue
            if nested_suffix in TEXT_FORMATS:
                tokens.update(text_tokens(simple_text(nested_path)))
            if nested_suffix in MAIN_FORMATS:
                files.append(nested_file)
        primary = [item for item in files if item["format"] == "PDF"]
        if not primary:
            primary = [item for item in files if item["format"] == "TXT"]
        if len(primary) == 1:
            main = primary[0]
        if not main and len(files) == 1 and files[0]["format"] not in {"HTML"}:
            main = files[0]
        if not main:
            main = original
    elif suffix in TEXT_FORMATS:
        tokens.update(text_tokens(simple_text(path / original["path"])))

    title = member_title(name, archive_id, section_parts)
    if archive_id == "medical" and section_parts and section_parts[-1] == "Surgery":
        title = member_title(name, archive_id, section_parts)
    feature = override(FEATURED, Path(name).stem)
    if feature:
        description = feature[0]
    else:
        description = describe(section, title)
    series, chapter = series_for(archive_id, section_parts, name)
    subtitle = override(SUBTITLE_OVERRIDES, Path(name).stem)
    category = category_for(archive_id, section, name)
    keywords = set()
    subject = (title + " " + section + " " + name).casefold()
    if "water" in subject or "purif" in subject or "disinfect" in subject:
        keywords.update(("drinking water", "water treatment", "safe water", "purification", "filtration"))
    if "first aid" in subject or "first-aid" in subject or "triage" in subject:
        keywords.update(("first aid", "emergency care", "trauma", "medical"))
    if "shelter" in subject or "tent" in subject or "camp" in subject:
        keywords.update(("shelter", "camping", "emergency shelter"))
    if "storage" in subject or "preserv" in subject or "canning" in subject:
        keywords.update(("food storage", "preservation", "preparedness"))
    if "map" in subject or "navigation" in subject or "direction" in subject:
        keywords.update(("maps", "navigation", "compass", "land navigation"))
    if "fishing" in subject:
        keywords.update(("fish", "fishing", "outdoors"))
    if "dent" in subject:
        keywords.update(("dental", "teeth", "oral health"))
    if "child" in subject or "pediatric" in subject or "newborn" in subject:
        keywords.update(("children", "pediatric", "infants"))
    if "radiation" in subject or "fallout" in subject or "radiological" in subject:
        keywords.update(("radiation", "fallout", "nuclear", "shelter"))

    return {
        "id": original["path"].split("/")[-1].split("-")[0],
        "title": title,
        "subtitle": subtitle,
        "subtitleSource": "curated" if subtitle else None,
        "description": description,
        "category": category,
        "section": section,
        "sections": section_parts or ["General"],
        "series": series,
        "chapter": chapter,
        "outline": [],
        "archive": archive_name,
        "archiveId": archive_id,
        "format": main["format"],
        "path": main["path"],
        "download": original["path"],
        "name": name,
        "size": original["size"],
        "pages": None,
        "text": bool(tokens),
        "availability": "local",
        "featured": feature[1] if feature else 0,
        "keywords": sorted(keywords),
        "sources": [member],
        "files": files,
        "containsHtml": any(item["format"] == "HTML" for item in files),
        "tokens": tokens,
        "hash": original["hash"],
        "issue": None,
    }


def inspect(document, path):
    if document["format"] == "PDF" and document.get("path"):
        info = pdf_info(path / document["path"])
        document["pages"] = info["pages"]
        document["text"] = info["text"]
        document["tokens"].update(info["tokens"])
        document["issue"] = info["issue"]
        document["outline"] = info["outline"]
        if not document["subtitle"] and info["subtitle"] and key(info["subtitle"]) != key(document["title"]):
            document["subtitle"] = info["subtitle"]
            document["subtitleSource"] = "pdf"
        if info["heading"] and key(info["heading"]) != key(document["title"]):
            stem = Path(document["name"]).stem
            if document["archiveId"] == "medical" and (
                re.match(r"^(\d+)([A-Za-z].*)$", stem) and document["section"] == "Pediatric Surgery and Medicine"
                or stem.startswith("mcga-shs_capt_guide_chap")
            ):
                document["title"] = title_from_filename(info["heading"] + ".pdf")
                if not document["subtitle"]:
                    document["subtitle"] = (document["series"] or document["section"])
                    if document["chapter"] is not None:
                        document["subtitle"] += f" / Chapter {document['chapter']}"
                    document["subtitleSource"] = "collection"
        if not document["subtitle"] and document["series"]:
            document["subtitle"] = document["series"]
            if document["chapter"] is not None:
                document["subtitle"] += f" / Chapter {document['chapter']}"
            document["subtitleSource"] = "collection"
    for item in document["files"]:
        if item["format"] == "PDF":
            info = pdf_info(path / item["path"])
            document["tokens"].update(info["tokens"])
            item["pages"] = info["pages"]
            item["text"] = info["text"]
            if info["issue"]:
                item["issue"] = info["issue"]
    return document


def js_output(path, variable, payload):
    path.write_text(f"window.{variable} = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
                    encoding="utf-8")


def online_documents():
    sources = json.loads((ROOT / "online_sources.json").read_text(encoding="utf-8"))
    documents = []
    for source in sources:
        documents.append({
            "id": "online-" + source["id"],
            "title": source["title"],
            "subtitle": source.get("subtitle"),
            "subtitleSource": "curated",
            "description": source["description"],
            "category": source["category"],
            "section": "Online reference",
            "sections": ["Online reference"],
            "series": None,
            "chapter": None,
            "outline": [],
            "archive": source["publisher"],
            "archiveId": "online",
            "format": source.get("format", "WEB"),
            "path": None,
            "download": None,
            "url": source["url"],
            "offline": source.get("offline"),
            "offlineType": source.get("offlineType"),
            "publisher": source["publisher"],
            "name": source["title"],
            "size": 0,
            "pages": None,
            "text": False,
            "availability": "online",
            "featured": source.get("featured", 0),
            "keywords": source.get("keywords", []),
            "sources": [],
            "files": [],
            "containsHtml": False,
            "tokens": set(),
            "hash": None,
            "issue": None,
        })
    return documents


def build(downloads, output, workers):
    documents = []
    issues = []
    archives = []
    seen = {}
    for archive_id, archive_name, archive_file in ARCHIVES:
        source = downloads / archive_file
        if not source.exists():
            note = "Not found in Downloads; Part 2 is included." if archive_id == "food-water-1" else "Not found in Downloads."
            archives.append({"id": archive_id, "name": archive_name, "status": "missing", "count": 0, "note": note})
            if archive_id != "food-water-1":
                issues.append(f"Missing archive: {archive_file}")
            continue
        if archive_id == "smuggling":
            with zipfile.ZipFile(source) as archive:
                original_count = sum(not member.is_dir() and member.filename.lower().endswith(".pdf")
                                     and not is_junk(safe_parts(member.filename)) for member in archive.infolist())
            archives.append({"id": archive_id, "name": archive_name, "status": "omitted", "count": 0,
                             "originalCount": original_count,
                             "note": "Not indexed: this archive centers on concealment, smuggling, and weapons caching. The original ZIP is unchanged."})
            continue
        count = 0
        with zipfile.ZipFile(source) as archive:
            for member in archive.infolist():
                if member.is_dir():
                    continue
                parts = safe_parts(member.filename)
                if is_junk(parts) or is_excluded(archive_id, parts[-1]):
                    continue
                if Path(parts[-1]).suffix.lower() not in {".pdf", ".txt", ".doc", ".docx", ".rtf", ".jpg", ".jpeg", ".gif", ".png", ".zip", ".rar"}:
                    continue
                payload = archive.read(member)
                if Path(parts[-1]).suffix.lower() == ".pdf" and not payload.startswith(b"%PDF"):
                    issues.append(f"Skipped non-PDF AppleDouble artifact: {member.filename}")
                    continue
                with tempfile.TemporaryDirectory(prefix="survival-library-") as tmp:
                    document = build_document(output, archive_id, archive_name, member.filename, payload, Path(tmp))
                if not document:
                    continue
                digest = document["hash"]
                if digest in seen:
                    existing = seen[digest]
                    existing["sources"].append(member.filename)
                    if document["section"] not in existing["sections"]:
                        existing["sections"].append(document["section"])
                    if document["path"] != existing["path"]:
                        (output / document["path"]).unlink(missing_ok=True)
                    if document["download"] != existing["download"]:
                        (output / document["download"]).unlink(missing_ok=True)
                    continue
                seen[digest] = document
                documents.append(document)
                count += 1
        note = None
        if archive_id == "field":
            note = "Navigation, civilian preparedness, and protective references are included; combat-specific and restricted documents are not indexed."
        if archive_id == "food-water-2":
            note = "Includes readable supplementary files and archives; explicit trapping material is not indexed."
        archives.append({"id": archive_id, "name": archive_name, "status": "included", "count": count, "note": note})

    if (downloads / "Medical(1).zip").exists():
        archives.append({"id": "medical-duplicate", "name": "Medical(1)", "status": "duplicate", "count": 0,
                         "note": "Duplicate Medical archive; not imported a second time."})

    online = online_documents()
    documents.extend(online)
    archives.append({"id": "online", "name": "Official online references", "status": "online", "count": len(online),
                     "note": "Vetted links to Ready.gov, CDC, FEMA, USDA, Red Cross, NOAA, NPS, and Hesperian."})

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        documents = list(executor.map(lambda document: inspect(document, output), documents))

    index = defaultdict(list)
    for position, document in enumerate(documents):
        if document["issue"]:
            issues.append(document["title"] + ": " + document["issue"])
        metadata = " ".join([document["title"], document["subtitle"] or "", document["series"] or "",
                             document["section"], document["archive"], document["description"], document.get("publisher") or "",
                             " ".join(document["keywords"]), document["name"]])
        tokens = document.pop("tokens")
        tokens.update(text_tokens(metadata))
        for item in document["files"]:
            tokens.update(text_tokens(item["name"]))
        for token in tokens:
            index[token].append(position)
        for item in document["files"]:
            item.pop("hash", None)
            item.pop("source", None)

    for document in documents:
        document.pop("hash", None)
        document["id"] = document["id"] or slug(document["title"])
        document["files"] = [item for item in document["files"]
                              if item["format"] in {"PDF", "TXT", "DOC", "DOCX", "RTF"}]
        if document["format"] == "HTML":
            document["format"] = format_for(document["download"])
            document["path"] = document["download"]

    data = {
        "version": 1,
        "generated": date.today().isoformat(),
        "edition": "local",
        "categories": CATEGORIES,
        "series": sorted({document["series"] for document in documents if document["series"]}),
        "archives": archives,
        "documents": documents,
        "issues": issues,
        "stats": {
            "documents": len(documents),
            "pdfs": sum(document["format"] == "PDF" for document in documents),
            "pages": sum(document["pages"] or 0 for document in documents),
            "indexed": sum(document["text"] for document in documents),
            "online": len(online),
            "accessible": len(documents),
            "tokens": len(index),
        },
    }
    js_output(output / "data.js", "SURVIVAL_DATA", data)
    js_output(output / "search-index.js", "SURVIVAL_INDEX", dict(sorted(index.items())))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    if not args.downloads.is_dir():
        parser.error(f"Downloads folder does not exist: {args.downloads}")
    args.output.mkdir(parents=True, exist_ok=True)
    data = build(args.downloads, args.output, args.workers)
    print(json.dumps(data["stats"], indent=2))
    print("Archives:", ", ".join(f"{archive['name']} ({archive['status']}: {archive['count']})" for archive in data["archives"]))
    if data["issues"]:
        print("Notes:")
        for issue in data["issues"]:
            print(" - " + issue)
    if args.output.resolve() == ROOT:
        import build_public
        print("Public edition:", json.dumps(build_public.build(), indent=2))


if __name__ == "__main__":
    main()
