import csv
import os
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# CONFIGURATION - Tweak these to fit your template
# ==========================================
TEMPLATE_PATH = "iot.png"      # Path to your blank certificate
FONT_PATH = "Italianno-Regular.ttf" # Path to your downloaded .ttf or .otf font
CSV_PATH = "participants.csv"              # Your list of names
OUTPUT_DIR = "iot_certs"      # Folder where the output will be saved

# Text Styling and Placement
TEXT_X = 1000       # X coordinate (Center of the text)
TEXT_Y = 720        # Y coordinate (Center of the text)
FONT_SIZE = 150     # Size of the font
TEXT_COLOR = (12, 38, 75)  # RGB color format (e.g., Dark Gray)
# ==========================================

def generate_certificates():
    # Create the output directory if it doesn't exist
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Load the font
    try:
        font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    except IOError:
        print(f"Error: Could not load font at '{FONT_PATH}'. Check the path.")
        return

    # Read the CSV
    try:
        with open(CSV_PATH, mode='r', encoding='utf-8') as file:
            reader = csv.reader(file)
            
            # Optional: Skip the header row if your CSV has one (like "Name")
            # next(reader, None) 

            for row in reader:
                if not row: 
                    continue # Skip empty rows
                
                name = row[0].strip().title()
                
                # 1. Open a fresh copy of the template
                img = Image.open(TEMPLATE_PATH)
                draw = ImageDraw.Draw(img)
                
                # 2. Draw the name on the image
                # anchor="mm" ensures the text is centered exactly on (TEXT_X, TEXT_Y)
                draw.text((TEXT_X, TEXT_Y), name, font=font, fill=TEXT_COLOR, anchor="mm")
                
                # 3. Save the specific certificate
                clean_name = name.replace(" ", "_")
                output_path = os.path.join(OUTPUT_DIR, f"{clean_name}_certificate.png")
                
                # Convert to RGB if saving as PDF or JPEG, but PNG handles transparency/RGBA fine
                if img.mode != 'RGB' and output_path.endswith('.jpg'):
                    img = img.convert('RGB')
                    
                img.save(output_path)
                print(f"Generated: {output_path}")
                
    except FileNotFoundError:
        print(f"Error: Could not find the CSV file at '{CSV_PATH}'.")

if __name__ == "__main__":
    print("Starting certificate generation...")
    generate_certificates()
    print("Done!")