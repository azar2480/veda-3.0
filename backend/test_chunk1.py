from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar

from config import file_path_url_template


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
                                print(f" text = {' '.join(line.split()[:4])} | avg_font_size = {avg_font_size} ")
                            else:
                                text += f"{line}\n"

                        except Exception as e:
                            # Ignore lines with non-text elements like images
                            continue
    except Exception as ex:
        #logger.log("read_pdf_file_with_header_advance", ex)
        text = ""
    return text

read_pdf_file_with_header_advance(file_path_url_template.format(14))