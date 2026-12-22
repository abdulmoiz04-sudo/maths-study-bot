import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="My All Subjects Study Bot", page_icon="📚", layout="centered")
st.title("📚 My All Subjects Study Bot")
st.write("Kisi bhi subject ki saved PDF ya practice photo se **fast, step-by-step** jawab!")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(BASE_DIR, "pdfs")
os.makedirs(PDF_DIR, exist_ok=True)

saved_key = ""
try:
    saved_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    saved_key = ""

def find_pdf_paths():
    found = []
    for folder in (PDF_DIR, BASE_DIR):
        if os.path.exists(folder):
            for fname in sorted(os.listdir(folder)):
                if fname.lower().endswith(".pdf"):
                    fpath = os.path.join(folder, fname)
                    if os.path.isfile(fpath) and fpath not in found:
                        found.append(fpath)
    return found

@st.cache_resource(show_spinner=False)
def get_uploaded_pdf_refs(api_key_str, paths_with_mtime):
    client = genai.Client(api_key=api_key_str)
    refs = []
    for path, _ in paths_with_mtime:
        ref = client.files.upload(file=path)
        refs.append((os.path.basename(path), ref))
    return refs

pdf_paths = find_pdf_paths()
pdf_names = [os.path.basename(p) for p in pdf_paths]

with st.sidebar:
    st.header("Settings")
    if saved_key:
        api_key = saved_key
        st.success("✅ API Key saved hai!")
    else:
        api_key = st.text_input("Gemini API Key:", type="password")
        st.caption("Free key: aistudio.google.com/apikey")

    lang_choice = st.selectbox(
        "Jawab ki zaban:",
        ["Auto (Sawal ki zaban)", "Roman Urdu", "Urdu", "English"],
    )

    if pdf_names:
        selected_pdf = st.selectbox(
            "Kaun si PDF scan karni hai?",
            ["All PDFs"] + pdf_names,
        )
    else:
        selected_pdf = "All PDFs"

    st.divider()
    st.subheader("Nayi Subject PDF Upload Karein")
    new_pdfs = st.file_uploader(
        "PDF select karein",
        type=["pdf"],
        accept_multiple_files=True,
    )
    if st.button("PDFs Save Karein"):
        if not new_pdfs:
            st.warning("Pehle koi PDF select karein.")
        else:
            for f in new_pdfs:
                save_path = os.path.join(PDF_DIR, f.name)
                with open(save_path, "wb") as out:
                    out.write(f.getvalue())
            st.cache_resource.clear()
            st.success(f"{len(new_pdfs)} PDF(s) save ho gayi!")
            st.rerun()

if not pdf_paths:
    st.warning("Abhi koi PDF nahi mili. Left sidebar se apni PDF upload karein.")
else:
    with st.expander(f"📚 Saved PDFs ({len(pdf_paths)})", expanded=False):
        for p in pdf_paths:
            size_mb = os.path.getsize(p) / (1024 * 1024)
            st.write(f"✅ **{os.path.basename(p)}** ({size_mb:.1f} MB)")

st.subheader("1. Practice Question Photo Upload Karein (Optional)")
uploaded_img = st.file_uploader(
    "Photo select karein (JPG, PNG, WEBP)",
    type=["png", "jpg", "jpeg", "webp"],
)
if uploaded_img:
    st.image(uploaded_img, caption="Uploaded Practice Photo", use_container_width=True)

st.subheader("2. Ya Apna Sawal Likhein (Optional)")
question = st.text_area(
    "Sawal yahan likhein:",
    placeholder="Kisi bhi subject ka sawal likhein...",
    height=90,
)

if st.button("PDF Mein Jawab Dhoondein", type="primary"):
    if not api_key:
        st.warning("Pehle API key Secrets mein ya sidebar mein paste karein.")
    elif not pdf_paths:
        st.warning("Pehle kam az kam 1 PDF upload karein.")
    elif not uploaded_img and not question.strip():
        st.warning("Kam az kam koi sawal likhein ya photo upload karein.")
    else:
        try:
            active_paths = (
                pdf_paths
                if selected_pdf == "All PDFs"
                else [p for p in pdf_paths if os.path.basename(p) == selected_pdf]
            )
            client = genai.Client(api_key=api_key)
            paths_key = tuple((p, os.path.getmtime(p)) for p in active_paths)

            with st.spinner("PDF tayyar kar raha hoon..."):
                pdf_refs = get_uploaded_pdf_refs(api_key, paths_key)

            lang_rule = (
                "Respond in the SAME language the user asked in (Urdu, Roman Urdu, or English)."
                if lang_choice == "Auto (Sawal ki zaban)"
                else f"Respond strictly in {lang_choice}."
            )

            contents = []
            for fname, ref in pdf_refs:
                contents.append(f"=== ATTACHED PDF FILE: {fname} ===")
                contents.append(ref)

            prompt_text = f"""
You are a precise multi-subject study tutor (Maths, Physics, Chemistry, Computer Science, Biology, English, etc.).
Answer the user's question(s) STRICTLY from the attached PDF file(s) above by visually reading every page, including scanned pages, equations, diagrams, tables, and handwritten notes.

Rules:
1. {lang_rule}
2. If a practice photo is attached below, carefully read ALL questions visible in the photo first and list them clearly.
3. For every question, visually find the exact matching question, concept, formula, or worked solution inside the attached PDF file(s).
4. Always cite the exact **PDF name** and **Page number**.
5. STRICT FORMATTING: Do NOT write long dense paragraphs. Format EVERY answer cleanly:
   - **Question:** ...
   - **Source:** PDF name, Page X
   - **Step 1:** (clear step; put math/science equations on their own line using $$...$$)
   - **Step 2:** ...
   - **Final Answer:** ...
6. Keep explanations crisp, fast, and easy to read on a phone screen.
7. If a question truly does NOT appear anywhere in the attached PDF pages, clearly say: "Maazrat, is sawal ka jawab aapki PDFs mein nahi mila." Do NOT invent answers from outside the PDFs.

USER QUESTION:
{question if question.strip() else "Please read all questions from the attached practice photo and present their answers from the PDF strictly in the Step 1, Step 2, Final Answer format above."}
"""
            contents.append(prompt_text)

            if uploaded_img:
                contents.append("=== ATTACHED PRACTICE PHOTO ===")
                contents.append(
                    types.Part.from_bytes(
                        data=uploaded_img.getvalue(),
                        mime_type=uploaded_img.type or "image/jpeg",
                    )
                )

            st.markdown("### Jawab:")

            def stream_response():
                for chunk in client.models.generate_content_stream(
                    model="gemini-3.5-flash-lite",
                    contents=contents,
                ):
                    if chunk.text:
                        yield chunk.text

            st.write_stream(stream_response())

        except Exception as e:
            st.cache_resource.clear()
            st.error(f"Error aaya: {e}")
