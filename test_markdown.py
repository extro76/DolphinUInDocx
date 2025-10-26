#!/usr/bin/env python3
"""
Test script to verify markdown conversion is working
"""
from demo_page import DOLPHIN, process_document
from utils.markdown_utils import MarkdownConverter
import os

def main():
    # Test with the PDF file
    pdf_path = 'demo/page_imgs/page_6.pdf'
    model_path = './hf_model'

    print('Testing PDF processing...')
    print(f'PDF path: {pdf_path}')
    print(f'Model path: {model_path}')

    if os.path.exists(pdf_path):
        print('PDF file found!')
        if os.path.exists(model_path):
            print('Model path found!')

            # Load model
            model = DOLPHIN(model_path)
            print('Model loaded successfully!')

            # Process document
            json_path, recognition_results = process_document(pdf_path, model, './results', max_batch_size=4)
            print(f'Processing completed. Results: {len(recognition_results)} elements')

            # Test markdown conversion
            # recognition_results is a list of pages, we need to flatten the elements
            all_elements = []
            for page in recognition_results:
                if 'elements' in page:
                    all_elements.extend(page['elements'])

            print(f'Flattened elements: {len(all_elements)} total elements')

            converter = MarkdownConverter()
            markdown_content = converter.convert(all_elements)
            print(f'Markdown conversion completed. Length: {len(markdown_content)}')

            # Save markdown to file
            with open('./results/test_output.md', 'w', encoding='utf-8') as f:
                f.write(markdown_content)
            print('Markdown saved to results/test_output.md')

            # Show first 500 characters of markdown
            if markdown_content:
                print("\n=== MARKDOWN PREVIEW ===")
                print(markdown_content[:500])
                print("=======================\n")
            else:
                print("WARNING: Markdown content is empty!")

        else:
            print('Model path not found!')
    else:
        print('PDF file not found!')

if __name__ == "__main__":
    main()
