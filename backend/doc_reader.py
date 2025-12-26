import pdfplumber
from pdfminer.high_level import extract_text
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar
from sqlalchemy import except_
from collections import Counter

import logger


def read_pdf_file(path):
    text = ""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text


def extract_with_pdfminer(path):
    text = extract_text(path)
    return text

def read_pdf_file_with_header(path):
    import pdfplumber
    text = ""

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(extra_attrs=["fontname", "size"])
            current_line = ""
            last_y = None

            for word in words:
                y = round(word["top"])
                word_text = word["text"]
                font_size = word["size"]

                # New line detected
                if last_y is not None and abs(y - last_y) > 2:
                    # Treat line as header if font size is large
                    if font_size >= 16:
                        text += f"# {current_line.strip()}\n"
                    elif font_size >= 13:
                        text += f"## {current_line.strip()}\n"
                    else:
                        text += current_line.strip() + "\n"
                    current_line = word_text + " "
                else:
                    current_line += word_text + " "

                last_y = y

            if current_line.strip():
                text += current_line.strip() + "\n"

    return text


from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar




def read_pdf_file_with_header_more_advance(path):
    text = ""
    page_no_count = 0
    try:
        font_size_counter = Counter()

        # First pass: Determine the most common font size (body font size)
        for page_layout in extract_pages(path):
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        try:
                            for char in text_line:
                                if isinstance(char, LTChar):
                                    font_size_counter[char.size] += 1
                        except Exception:
                            continue  # Skip lines with unexpected structure

        # Handle case where no LTChar is found
        if not font_size_counter:
            print("Warning: No text found with identifiable font sizes.")
            return ""

        # Get the most frequent font size as body font size
        body_font_size = font_size_counter.most_common(1)[0][0]

        # Second pass: Extract text with header detection
        for page_layout in extract_pages(path):
            page_no_count += 1
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        try:
                            line = text_line.get_text().strip()
                            if not line:
                                continue

                            font_sizes = []
                            font_names = []
                            try:
                                for character in text_line:
                                    if isinstance(character, LTChar):
                                        font_sizes.append(character.size)
                                        font_names.append(character.fontname)
                            except Exception:
                                pass  # Skip any unexpected character types

                            avg_font_size = max(font_sizes) if font_sizes else 0

                            # Heuristics for headers
                            is_bold = avg_font_size > body_font_size
                            is_font_bold = any("Bold" in font for font in font_names)
                            words = line.split()
                            is_title_case = all(word[0].isupper() for word in words if word.isalpha())
                            starts_with_alphanum = line[0].isalnum()
                            first_word = line.split()[0]
                            title_len = len(first_word)
                            is_start_from_capital = line.lstrip() and line.lstrip()[0].isupper()

                            score = 0
                            if is_bold and starts_with_alphanum and title_len >= 4:
                                if avg_font_size > body_font_size * 1.4:
                                    score += 2
                                elif avg_font_size > body_font_size * 1.1:
                                    score += 1

                            # Header classification
                            if score >= 2:
                                text += f"# {line} #\n"
                            elif score == 1:
                                text += f"## {line} ##\n"
                            else:
                                text += f"{line}\n"
                                #text += f"\n<<PAGE_NO={page_no_count}>>\n"

                        except Exception:
                            continue

    except Exception as ex:
        import traceback
        print("Error in read_pdf_file_with_header_more_advance:", ex)
        traceback.print_exc()
        text = ""

    return text



def read_pdf_file_with_header_more_advance_old(path):
    text = ""
    try:

        from collections import Counter
        text = ""
        font_size_counter = Counter()
        lines = []

        # First pass to gather font size frequencies
        for page_layout in extract_pages(path):
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        font_sizes = [char.size for char in text_line if isinstance(char, LTChar)]
                        for size in font_sizes:
                            font_size_counter[size] += 1

        body_font_size = font_size_counter.most_common(1)[0][0]
        print(f"body_font_size = {body_font_size}")
        # Second pass for content extraction
        for page_layout in extract_pages(path):
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        try:
                            font_sizes = []
                            font_names = []
                            for character in text_line:
                                if isinstance(character, LTChar):
                                    font_sizes.append(character.size)
                                    font_names.append(character.fontname)

                            avg_font_size = max(font_sizes) if font_sizes else 0
                            is_bold = any("Bold" in font for font in font_names)
                            bold_fonts = [font for font in font_names if "Bold" in font]
                            print("Detected bold font names:", bold_fonts)

                            line = text_line.get_text().strip()
                            if not line:
                                continue

                            is_title_case = line.istitle()
                            is_short = len(line.split()) <= 10
                            has_little_punctuation = line.count('.') <= 1 and ',' not in line

                            score = 0
                            if avg_font_size > body_font_size * 1.4: score += 2
                            elif avg_font_size > body_font_size * 1.2: score += 1
                            if is_bold: score += 1
                            if is_title_case: score += 1
                            if is_short and has_little_punctuation: score += 1

                            if score >= 4:
                                text += f"# {line} #\n"
                                print(f"title score = {score} | text ={line} | avg_font_size ={avg_font_size} | is_bold ={is_bold} | is_title_case={is_title_case} | is_short ={is_short} | has_little_punctuation ={has_little_punctuation}")
                            elif score >= 3:
                                text += f"## {line} ##\n"
                                print(f"title score = {score} | text ={line} | avg_font_size ={avg_font_size} | is_bold ={is_bold} | is_title_case={is_title_case} | is_short ={is_short} | has_little_punctuation ={has_little_punctuation}")
                            else:
                                text += f"{line}\n"

                        except:
                            continue
    except Exception as ex:
        logger.log("read_pdf_file_with_header_advance", ex)
        text = ""
    return text




def read_pdf_file_with_header_advance(path):
    text = ""
    try:
        for page_layout in extract_pages(path):
            for element in page_layout:
                if isinstance(element, LTTextContainer):
                    for text_line in element:
                        try:
                            font_sizes = []

                            # Gather font sizes from characters
                            for character in text_line:
                                if isinstance(character, LTChar):
                                    font_sizes.append(character.size)

                            # Determine average font size for the line
                            avg_font_size = max(font_sizes) if font_sizes else 0

                            # Assign headers based on font size
                            line = text_line.get_text().strip()
                            is_start_from_capital = line.lstrip() and line.lstrip()[0].isupper()
                            if avg_font_size >= 16 and is_start_from_capital:
                                text += f"# {line} #\n"
                            elif avg_font_size > 12 and is_start_from_capital:
                                text += f"## {line} ##\n"
                            else:
                                text += f"{line}\n"
                        except Exception as e:
                            # Ignore lines with non-text elements like images
                            continue
    except Exception as ex:
        logger.log("read_pdf_file_with_header_advance", ex)
        text = ""
    return text

import re

def read_pdf_file_with_header_advance_old(path):
    text = ""

    for page_layout in extract_pages(path):
        last_fontsize = None
        line_text = ""

        for element in page_layout:
            if isinstance(element, LTTextContainer):
                for text_line in element:
                    font_sizes = []

                    # Gather font sizes from characters
                    for character in text_line:
                        if isinstance(character, LTChar):
                            font_sizes.append(character.size)

                    # Determine average font size for the line
                    avg_font_size = max(font_sizes) if font_sizes else 0

                    # Assign headers based on font size
                    line = text_line.get_text().strip()
                    is_start_from_capital = line.lstrip() and line.lstrip()[0].isupper()

                    if avg_font_size >= 16 and is_start_from_capital:
                        text += f"# {line} #\n"
                    elif avg_font_size >= 12 and is_start_from_capital:
                        text += f"## {line} ##\n"
                    else:
                        text += f"{line}\n"

    return text
