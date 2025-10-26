import streamlit as st
import os
import json
import uuid
import shutil
from PIL import Image
import tempfile
import re

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None
from docx import Document
from docx.shared import Inches
from datetime import datetime

# Import existing Dolphin modules
from demo_page import DOLPHIN, process_document
from demo_layout import process_layout
from utils.utils import visualize_layout, save_layout_json
from utils.markdown_utils import MarkdownConverter
from utils.utils import setup_output_dirs

st.set_page_config(layout="wide")
st.title("🐬 Dolphin Document Parser")

# Initialize session state for projects
if 'current_project' not in st.session_state:
    st.session_state.current_project = None
if 'processing_done' not in st.session_state:
    st.session_state.processing_done = False

# Project management functions
def create_project_id(filename):
    """Create unique project ID"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = os.path.splitext(filename)[0]
    return f"{timestamp}_{name}_{str(uuid.uuid4())[:8]}"

def save_project(project_id, source_filename, markdown_content, results_dir):
    """Save project to disk"""
    project_dir = os.path.join("projects", project_id)
    os.makedirs(project_dir, exist_ok=True)

    vis_files = [f for f in os.listdir(results_dir) if f.endswith("_layout.png")]

    # Save project metadata
    metadata = {
        "id": project_id,
        "filename": source_filename,
        "created_at": datetime.now().isoformat(),
        "total_pages": len(vis_files)
    }

    with open(os.path.join(project_dir, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    # Copy results to project directory
    for item in os.listdir(results_dir):
        src_path = os.path.join(results_dir, item)
        dst_path = os.path.join(project_dir, os.path.basename(item))
        if os.path.isfile(src_path):
            shutil.copy2(src_path, dst_path)

    # Save markdown content
    with open(os.path.join(project_dir, "output.md"), "w", encoding="utf-8") as f:
        f.write(markdown_content)

    return project_dir

def load_projects():
    """Load all saved projects"""
    projects_dir = "projects"
    if not os.path.exists(projects_dir):
        return []

    projects = []
    for item in os.listdir(projects_dir):
        project_path = os.path.join(projects_dir, item)
        if os.path.isdir(project_path):
            metadata_file = os.path.join(project_path, "metadata.json")
            if os.path.exists(metadata_file):
                with open(metadata_file, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                projects.append(metadata)

    # Sort by creation date (newest first)
    projects.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return projects

def delete_project(project_id):
    """Delete a project"""
    project_dir = os.path.join("projects", project_id)
    if os.path.exists(project_dir):
        shutil.rmtree(project_dir)
        return True
    return False

def extract_table_html(markdown_content):
    """Extract table HTML from markdown content"""
    table_pattern = re.compile(r'<table.*?>.*?</table>', re.DOTALL)
    tables = table_pattern.findall(markdown_content)
    return tables[0] if tables else None

def convert_html_table_to_docx(doc, table_html):
    """Convert HTML table to DOCX table"""
    if not BeautifulSoup:
        doc.add_paragraph("[Cannot parse table, 'beautifulsoup4' is not installed]")
        return

    try:
        soup = BeautifulSoup(table_html, 'html.parser')
        table = soup.find('table')
        if not table: return

        rows = table.find_all('tr')
        if not rows: return

        # Determine number of columns from the first row
        header_cells = rows[0].find_all(['th', 'td'])
        if not header_cells: return
        num_cols = len(header_cells)

        # Create DOCX table
        docx_table = doc.add_table(rows=1, cols=num_cols)
        docx_table.style = 'Table Grid'

        # Populate header
        hdr_cells = docx_table.rows[0].cells
        for i, cell in enumerate(header_cells):
            hdr_cells[i].text = cell.get_text().strip()

        # Populate body
        for row in rows[1:]:
            cells = row.find_all('td')
            row_cells = docx_table.add_row().cells
            for i, cell in enumerate(cells):
                if i < num_cols:
                    row_cells[i].text = cell.get_text().strip()

        doc.add_paragraph()  # Add space after table

    except Exception as e:
        doc.add_paragraph(f"[Error converting table: {str(e)}]")

def export_to_docx(markdown_content, save_dir):
    """Convert Markdown to DOCX preserving layout"""
    try:
        doc = Document()
        doc.add_heading('Parsed Document', 0)

        # Process markdown content
        lines = markdown_content.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.startswith('#'):
                level = len(line.split(' ')[0])
                title = line.lstrip('#').strip()
                doc.add_heading(title, level=min(level, 4))
            elif line.startswith('- '):
                doc.add_paragraph(line[2:], style='List Bullet')
            elif '<table>' in line:
                if BeautifulSoup:
                    table_html = extract_table_html(markdown_content)
                    if table_html:
                        convert_html_table_to_docx(doc, table_html)
                else:
                    doc.add_paragraph("[HTML Table - install 'beautifulsoup4' for conversion]")
            elif line.startswith('![Figure'):
                fig_match = re.search(r'!\[Figure.*?\]\((.*?)\)', line)
                if fig_match:
                    fig_path_rel = fig_match.group(1).replace("../", "") # make relative to project root
                    full_fig_path = os.path.join(save_dir, fig_path_rel)

                    if os.path.exists(full_fig_path):
                        doc.add_picture(full_fig_path, width=Inches(6.0))
                        # Use figure caption from markdown if available
                        caption_match = re.search(r'!\[(.*?)\]', line)
                        caption = caption_match.group(1) if caption_match else "Figure"
                        doc.add_paragraph(caption, style='Caption')
                    else:
                        doc.add_paragraph(f"[Image not found at {full_fig_path}]")
            elif not line.startswith('<'): # Avoid adding html table tag as paragraph
                doc.add_paragraph(line)

        # Save DOCX
        docx_filename = f"parsed_document_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        docx_path = os.path.join(save_dir, docx_filename)
        doc.save(docx_path)
        return docx_path

    except Exception as e:
        st.error(f"Error exporting to DOCX: {str(e)}")
        return None

# Sidebar for configuration and project management
st.sidebar.header("Configuration")
model_path = st.sidebar.text_input("Model Path", "./hf_model")
max_batch_size = st.sidebar.slider(
    "Max Batch Size",
    1, 16, 8,
    help="Maximum number of document elements to process in parallel. Higher values = faster processing but more memory usage."
)
alpha = st.sidebar.slider(
    "Visualization Alpha",
    0.1, 1.0, 0.3,
    help="Transparency of layout overlay in visualizations. Lower values = more transparent overlays."
)

# Project Management Section
st.sidebar.header("📁 Project Management")

if st.sidebar.button("🔄 Start New Project", use_container_width=True):
    st.session_state.current_project = None
    st.session_state.processing_done = False
    st.rerun()

# Load existing projects
projects = load_projects()
if projects:
    st.sidebar.subheader("Saved Projects")
    for project in projects[:5]:  # Show only last 5 projects
        col1, col2 = st.sidebar.columns([3, 1])
        with col1:
            if st.button(f"📄 {project['filename'][:20]}...", key=f"load_{project['id']}"):
                st.session_state.current_project = project['id']
                st.session_state.processing_done = True
                st.rerun()
        with col2:
            if st.button("🗑️", key=f"delete_{project['id']}"):
                if delete_project(project['id']):
                    st.success("Project deleted!")
                    st.rerun()
                else:
                    st.error("Failed to delete project")

    if len(projects) > 5:
        st.sidebar.info(f"📚 And {len(projects) - 5} more projects...")
else:
    st.sidebar.info("No saved projects yet")

# Check if a project is loaded
current_project = st.session_state.current_project
if current_project:
    project_dir = os.path.join("projects", current_project)
    if os.path.exists(project_dir):
        # Load project data
        metadata_file = os.path.join(project_dir, "metadata.json")
        if os.path.exists(metadata_file):
            with open(metadata_file, "r", encoding="utf-8") as f:
                metadata = json.load(f)

            st.header(f"📂 Project: {metadata['filename']}")
            st.caption(f"Pages: {metadata['total_pages']} | Created: {metadata['created_at'][:19].replace('T', ' ')}")

            # Display project results
            col1, col2 = st.columns(2)

            with col1:
                st.subheader("📝 Markdown Output")
                markdown_file = os.path.join(project_dir, "output.md")
                if os.path.exists(markdown_file):
                    with open(markdown_file, "r", encoding="utf-8") as f:
                        markdown_content = f.read()
                    st.text_area("Markdown Content", markdown_content, height=400, key="md_loaded")

                    # Export to DOCX from loaded project
                    if st.button("📄 Export to DOCX", key="export_loaded"):
                        with st.spinner("Converting to DOCX..."):
                            docx_path = export_to_docx(markdown_content, project_dir)
                            if docx_path:
                                st.success(f"✅ DOCX exported successfully!")
                                with open(docx_path, "rb") as f:
                                    st.download_button("📥 Download DOCX", f, file_name=os.path.basename(docx_path), key="download_loaded")
                            else:
                                st.error("❌ Failed to export DOCX.")
                else:
                    st.warning("Markdown file not found.")

            with col2:
                st.subheader("🖼️ Layout Visualization")
                # Show visualization files
                vis_files = sorted([f for f in os.listdir(project_dir) if f.endswith("_layout.png")])
                if vis_files:
                    for vis_file in vis_files:
                        vis_path = os.path.join(project_dir, vis_file)
                        vis_image = Image.open(vis_path)
                        st.image(vis_image, caption=f"Layout for {vis_file}", use_container_width=True)
                else:
                    st.info("No layout visualizations found in this project.")

            # Show JSON in expander
            json_files = sorted([f for f in os.listdir(project_dir) if f.endswith(".json") and 'metadata' not in f])
            if json_files:
                with st.expander("📄 View Raw JSON Output"):
                    for json_file in json_files:
                        st.subheader(json_file)
                        with open(os.path.join(project_dir, json_file), 'r', encoding='utf-8') as f:
                            st.json(json.load(f))

    else:
        st.error("Project directory not found. It may have been deleted.")
        st.session_state.current_project = None

else: # No project is loaded, show uploader
    uploaded_file = st.file_uploader("Upload a PDF or Image file to start a new project", type=["pdf", "png", "jpg", "jpeg"])

    if uploaded_file is not None:
        # Show file info
        st.info(f"📄 File: {uploaded_file.name} ({uploaded_file.size / 1024:.2f} KB)")

        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            input_path = tmp_file.name

        # Load model
        if 'model' not in st.session_state:
            if os.path.exists(model_path):
                with st.spinner("Loading Dolphin model..."):
                    st.session_state.model = DOLPHIN(model_path)
                st.success("Model loaded successfully!")
            else:
                st.error(f"Model path '{model_path}' not found. Please check the path in the sidebar.")
                st.stop()
        model = st.session_state.model

        # Process button
        if st.button("🚀 Process Document", use_container_width=True):
            st.session_state.processing_done = False
            results_dir = tempfile.mkdtemp()
            setup_output_dirs(results_dir)

            # Phase 1: Layout Analysis
            with st.spinner("🔍 Phase 1: Analyzing document layout..."):
                try:
                    process_layout(input_path, model, results_dir, alpha)
                    st.success("✅ Layout analysis completed!")
                except Exception as e:
                    st.error(f"Layout analysis failed: {e}")
                    st.stop()

            # Phase 2: Content Processing
            with st.spinner("📝 Phase 2: Extracting document content..."):
                try:
                    json_path_full, recognition_results = process_document(input_path, model, results_dir, max_batch_size)
                    st.success("✅ Content extraction completed!")
                except Exception as e:
                    st.error(f"Content processing failed: {e}")
                    st.stop()

            # Auto-save project
            if recognition_results:
                with st.spinner("💾 Saving project..."):
                    project_id = create_project_id(uploaded_file.name)

                    # Flatten elements from pages
                    all_elements = []
                    for page in recognition_results:
                        if 'elements' in page:
                            all_elements.extend(page['elements'])

                    markdown_converter = MarkdownConverter()
                    markdown_content = markdown_converter.convert(all_elements)

                    project_dir = save_project(project_id, uploaded_file.name, markdown_content, results_dir)
                    st.session_state.current_project = project_id
                    st.session_state.processing_done = True
                    st.success(f"Project '{project_id}' saved!")
                    st.rerun()

    elif not projects:
        st.info("Upload a file to begin.")


if __name__ == "__main__":
    # This check is now implicit in the main app flow
    pass
