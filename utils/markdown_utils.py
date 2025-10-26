""" 
Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
SPDX-License-Identifier: MIT
"""

import re
import base64
from typing import List, Dict, Any, Optional


def extract_table_from_html(html_string):
    """Extract and clean table tags from HTML string"""
    try:
        table_pattern = re.compile(r'<table.*?>.*?</table>', re.DOTALL)
        tables = table_pattern.findall(html_string)
        tables = [re.sub(r'<table[^>]*>', '<table>', table) for table in tables]
        return '\n'.join(tables)
    except Exception as e:
        print(f"extract_table_from_html error: {str(e)}")
        return f"<table><tr><td>Error extracting table: {str(e)}</td></tr></table>"


class MarkdownConverter:
    """Convert structured recognition results to Markdown format"""
    
    def __init__(self):
        # Define heading levels for different section types
        self.heading_levels = {
            'sec_0': '#',
            'sec_1': '##',
            'sec_2': '###',
            'sec_3': '###',
            'sec_4': '###',
            'sec_5': '###',
        }
        
        # Define which labels need special handling
        self.special_labels = {
            'sec_0', 'sec_1', 'sec_2', 'sec_3', 'sec_4', 'sec_5',
            'list', 'equ', 'tab', 'fig', 'header', 'para', 'foot', 'cap',
            'fnote', 'reference', 'half_para', 'page_separator'
        }

        # Define replacements for special formulas
        self.replace_dict = {
            r'\bm': r'\mathbf ',
            r'\eqno': r'\quad ',
            r'\quad': r'\quad ',
            r'\leq': r'\leq ',
            r'\pm': r'\pm ',
            r'\varmathbb': r'\mathbb ',
            r'\in fty': r'\infty',
            r'\mu': r'\mu ',
            r'\cdot': r'\cdot ',
            r'\langle': r'\langle ',
            r'\pm': r'\pm '
        }
    
    def try_remove_newline(self, text: str) -> str:
        try:
            # Preprocess text to handle line breaks
            text = text.strip()
            text = text.replace('-\n', '')
            
            # Handle Chinese text line breaks
            def is_chinese(char):
                return '\u4e00' <= char <= '\u9fff'

            lines = text.split('\n')
            processed_lines = []
            
            # Process all lines except the last one
            for i in range(len(lines)-1):
                current_line = lines[i].strip()
                next_line = lines[i+1].strip()
                
                # Always add the current line, but determine if we need a newline
                if current_line:  # If current line is not empty
                    if next_line:  # If next line is not empty
                        # For Chinese text handling
                        if is_chinese(current_line[-1]) and is_chinese(next_line[0]):
                            processed_lines.append(current_line)
                        else:
                            processed_lines.append(current_line + ' ')
                    else:
                        # Next line is empty, add current line with newline
                        processed_lines.append(current_line + '\n')
                else:
                    # Current line is empty, add an empty line
                    processed_lines.append('\n')
            
            # Add the last line
            if lines and lines[-1].strip():
                processed_lines.append(lines[-1].strip())
            
            text = ''.join(processed_lines)
            return text
        
        except Exception as e:
            print(f"try_remove_newline error: {str(e)}")
            return text  # Return original text on error

    def _handle_text(self, text: str) -> str:
        """
        Process regular text content, preserving paragraph structure
        """
        try:
            if not text:
                return ""
            
            # Process formulas in text before handling other text processing
            text = self._process_formulas_in_text(text)
            text = self.try_remove_newline(text)
            return text
        except Exception as e:
            print(f"_handle_text error: {str(e)}")
            return text  # Return original text on error
    
    def _process_formulas_in_text(self, text: str) -> str:
        """
        Process mathematical formulas in text by iteratively finding and replacing formulas.
        - Identify inline and block formulas
        - Replace newlines within formulas with \\
        """
        try:
            text = text.replace(r'\upmu', r'\mu')
            for key, value in self.replace_dict.items():
                text = text.replace(key, value)
            return text
        
        except Exception as e:
            print(f"_process_formulas_in_text error: {str(e)}")
            return text  # Return original text on error
    
    def _remove_newline_in_heading(self, text: str) -> str:
        """
        Remove newline in heading
        """
        try:
            # Handle Chinese text line breaks
            def is_chinese(char):
                return '\u4e00' <= char <= '\u9fff'
            
            # Check if the text contains Chinese characters
            if any(is_chinese(char) for char in text):
                return text.replace('\n', '')
            else:
                return text.replace('\n', ' ')

        except Exception as e:
            print(f"_remove_newline_in_heading error: {str(e)}")
            return text
    
    def _handle_heading(self, text: str, label: str) -> str:
        """
        Convert section headings to appropriate markdown format
        """
        try:
            level = self.heading_levels.get(label, '#')
            text = text.strip()
            text = self._remove_newline_in_heading(text)
            text = self._handle_text(text)
            return f"{level} {text}\n\n"
        
        except Exception as e:
            print(f"_handle_heading error: {str(e)}")
            return f"# Error processing heading: {text}\n\n"
    
    def _handle_list_item(self, text: str) -> str:
        """
        Convert list items to markdown list format
        """
        try:
            return f"- {text.strip()}\n"
        except Exception as e:
            print(f"_handle_list_item error: {str(e)}")
            return f"- Error processing list item: {text}\n"
    
    def _handle_figure(self, text: str, section_count: int) -> str:
        """
        Handle figure content
        """
        try:
            # Check if it's a file path starting with "figures/"
            if text.startswith("figures/"):
                # Convert to relative path from markdown directory to figures directory
                relative_path = f"../{text}"
                return f"![Figure {section_count}]({relative_path})\n\n"

            # Check if it's already a markdown format image link
            if text.startswith("!["):
                # Already in markdown format, return directly
                return f"{text}\n\n"

            # If it's still base64 format, maintain original logic
            if text.startswith("data:image/"):
                return f"![Figure {section_count}]({text})\n\n"
            elif ";" in text and "," in text:
                return f"![Figure {section_count}]({text})\n\n"
            else:
                # Assume it's raw base64, convert to data URI
                img_format = "png"
                data_uri = f"data:image/{img_format};base64,{text}"
                return f"![Figure {section_count}]({data_uri})\n\n"
                
        except Exception as e:
            print(f"_handle_figure error: {str(e)}")
            return f"*[Error processing figure: {str(e)}]*\n\n"

    def _handle_table(self, text: str) -> str:
        """
        Convert table content to markdown format
        """
        try:
            if not text.strip():
                return "*[Empty table]*\n\n"

            # If it's already HTML table, convert to markdown
            if '<table' in text.lower():
                markdown_table = self._html_table_to_markdown(text)
                return markdown_table + '\n\n'
            else:
                # If it's plain text, treat as simple table
                return f"{text}\n\n"

        except Exception as e:
            return f"*[Error processing table: {str(e)}]*\n\n"

    def _html_table_to_markdown(self, html_text: str) -> str:
        """
        Convert HTML table to markdown table format
        """
        try:
            # Try to import BeautifulSoup
            try:
                from bs4 import BeautifulSoup
            except ImportError:
                # BeautifulSoup not available, return HTML as code block
                return f"```html\n{html_text}\n```\n\n"

            soup = BeautifulSoup(html_text, 'html.parser')
            table = soup.find('table')

            if not table:
                return f"*[No table found in HTML]*\n\n"

            markdown_lines = []

            # Process each row
            for row in table.find_all('tr'):
                cells = row.find_all(['th', 'td'])
                if cells:
                    # Extract text from each cell
                    row_data = [cell.get_text().strip() for cell in cells]
                    markdown_lines.append('| ' + ' | '.join(row_data) + ' |')

                    # Add header separator after first row
                    if row == table.find('tr'):
                        markdown_lines.append('| ' + ' | '.join(['---'] * len(row_data)) + ' |')

            return '\n'.join(markdown_lines) + '\n\n'

        except Exception as e:
            print(f"_html_table_to_markdown error: {str(e)}")
            return f"*[Error converting HTML table: {str(e)}]*\n\n"

    def _handle_formula(self, text: str) -> str:
        """
        Handle formula-specific content
        """
        try:
            text = text.strip('$').rstrip(r"\ ").replace(r'\upmu', r'\mu')
            for key, value in self.replace_dict.items():
                text = text.replace(key, value)
            processed_text = '$$' + text + '$$'
            return f"{processed_text}\n\n"

        except Exception as e:
            print(f"_handle_formula error: {str(e)}")
            return f"*[Error processing formula: {str(e)}]*\n\n"

    def convert(self, recognition_results: List[Dict[str, Any]]) -> str:
        """
        Convert recognition results to markdown format
        """
        try:
            if not recognition_results:
                return "No recognition results to convert."

            markdown_content = []

            for section_count, result in enumerate(recognition_results):
                try:
                    label = result.get('label', '')
                    text = result.get('text', '').strip()

                    # Skip empty text
                    if not text:
                        continue

                    # Handle different content types
                    if label in {'sec_0', 'sec_1', 'sec_2', 'sec_3', 'sec_4', 'sec_5'}:
                        markdown_content.append(self._handle_heading(text, label))
                    elif label == 'header':
                        markdown_content.append(self._handle_heading(text, 'sec_1'))
                    elif label == 'fig':
                        markdown_content.append(self._handle_figure(text, section_count))
                    elif label == 'tab':
                        markdown_content.append(self._handle_table(text))
                    elif label == 'equ':
                        markdown_content.append(self._handle_formula(text))
                    elif label == 'list':
                        markdown_content.append(self._handle_list_item(text))
                    elif label == 'code':
                        markdown_content.append(f"```bash\n{text}\n```\n\n")
                    elif label == 'para':
                        # Handle paragraph text
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"{processed_text}\n\n")
                    elif label == 'foot':
                        # Handle footer text (smaller text)
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"<small>{processed_text}</small>\n\n")
                    elif label == 'cap':
                        # Handle caption text (italic)
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"*{processed_text}*\n\n")
                    elif label == 'fnote':
                        # Handle footnote text (superscript-like)
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"<sup>{processed_text}</sup>\n\n")
                    elif label == 'reference':
                        # Handle reference text (smaller font)
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"<small>{processed_text}</small>\n\n")
                    elif label == 'half_para':
                        # Handle half paragraph (shorter paragraph)
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"{processed_text}\n\n")
                    elif label == 'page_separator':
                        # Handle page separator (page break)
                        markdown_content.append(f"\n---\n\n")
                    else:
                        # Handle any other label types as regular text
                        processed_text = self._handle_text(text)
                        markdown_content.append(f"{processed_text}\n\n")

                except Exception as e:
                    # Add a placeholder for the failed item
                    markdown_content.append(f"*[Error processing content]*\n\n")

            # Join all content and apply post-processing
            result = ''.join(markdown_content)
            return result

        except Exception as e:
            return f"Error generating markdown content: {str(e)}"
