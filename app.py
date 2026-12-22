import os
import streamlit as st
from pypdf import PdfReader
from google import genai
from google.genai import types

st.set_page_config(page_title="My Maths Study Bot", page_icon="📐", layout="centered")
st.title("📐 My Personal Maths Study Bot")
st.write("Exam ki tayyari aur practice ke liye apni saved Maths PDFs ya photo se sawal solve karein!")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(BASE_DIR, "pdfs")
os.makedirs(PDF_DIR, exist_ok=True)

saved_key = ""
try:
    saved_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    saved_key = ""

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

    allow_general = st.checkbox(
        "PDF mein na mile to khud solve karke samjhao",
        value=True,
    )

    st.divider()
    st.subheader("Nayi PDF Upload Karein")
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
            st.cache_data.clear()
            st.success(f"{len(new_pdfs)} PDF(s) save ho gayi!")
            st.rerun()

@st.cache_data
def load_all_pdfs(base_dir, pdf_dir):
    found_paths = []
    for folder in (pdf_dir, base_dir):
        if os.path.exists(folder):
            for fname in sorted(os.listdir(folder)):
                if fname.lower().endswith(".pdf"):
                    fpath = os.path.join(folder, fname)
                    if os.path.isfile(fpath) and fpath not in found_paths:
                        found_paths.append(fpath)

    chunks = []
    summary = []
    for fpath in found_paths:
        fname = os.path.basename(fpath)
        try:
            reader = PdfReader(fpath)
            char_count = 0
            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                char_count += len(text.strip())
                chunks.append(f"=== PDF: {fname} | Page {i + 1} ===\n{text}")
            summary.append((fname, len(reader.pages), char_count))
        except Exception:
            summary.append((fname, 0, -1))
    return "\n\n".join(chunks), summary

pdf_content, pdf_summary = load_all_pdfs(BASE_DIR, PDF_DIR)

if not pdf_summary:
    st.warning("Abhi koi PDF load nahi hui. Left sidebar se PDF upload karein.")
else:
    with st.expander(f"📚 Saved Knowledge Base ({len(pdf_summary)} PDFs)", expanded=False):
        for name, pages, chars in pdf_summary:
            if chars == -1:
                st.error(f"❌ **{name}**: Read error.")
            elif chars == 0:
                st.warning(f"⚠️ **{name}** ({pages} pages): Scanned PDF hai (text extract nahi hua).")
            else:
                st.write(f"✅ **{name}** — {pages} pages ({chars} characters read)")

st.subheader("1. Practice Question / Past Paper Photo Upload Karein (Optional)")
uploaded_img = st.file_uploader(
    "Photo select karein (JPG, PNG, WEBP)",
    type=["png", "jpg", "jpeg", "webp"],
)
if uploaded_img:
    st.image(uploaded_img, caption="Uploaded Practice Photo", use_container_width=True)

st.subheader("2. Ya Apna Maths Sawal Likhein (Optional)")
question = st.text_area(
    "Sawal yahan likhein:",
    placeholder="Maslan: Evaluate integral of tan(x)/(cos(x)+sec(x)) dx",
    height=90,
)

if st.button("Jawab Dhoondein", type="primary"):
    if not api_key:
        st.warning("Pehle API key Secrets mein ya left sidebar mein paste karein.")
    elif not uploaded_img and not question.strip():
        st.warning("Kam az kam koi sawal likhein ya practice photo upload karein.")
    else:
        with st.spinner("Photo aur PDFs analyze kar raha hoon..."):
            try:
                client = genai.Client(api_key=api_key)
                lang_rule = (
                    "Respond in the SAME language the user asked in (Urdu, Roman Urdu, or English)."
                    if lang_choice == "Auto (Sawal ki zaban)"
                    else f"Respond strictly in {lang_choice}."
                )

                if allow_general:
                    fallback_rule = (
                        "5. First search the provided PDF content. If found, clearly cite the exact **PDF name** and **Page number**. "
                        "If NOT found in the PDF content, clearly write a note: 'Note: Ye sawal exact PDF text mein nahi mila, lekin neeche iska step-by-step Maths solution diya gaya hai:' and then solve EVERY question completely step by step."
                    )
                else:
                    fallback_rule = (
                        "5. Answer ONLY using the PDF content provided. Always cite exact **PDF name** and **Page number**. "
                        "If NOT found in the PDF content, clearly say: 'Maazrat, is sawal ka jawab aapki saved PDFs mein nahi mila.'"
                    )

                prompt_text = f"""
You are an expert Maths tutor for exam preparation and practice.

Rules:
1. {lang_rule}
2. If an image is attached, carefully read ALL Maths questions visible in the image (even if slightly dim or angled) and write each question clearly first.
3. Show clear, accurate step-by-step solutions with proper LaTeX equations ($...$ or $$...$$).
4. Keep explanations easy to understand for a student revising for exams.
{fallback_rule}

PDF CONTENT:
{pdf_content}

USER QUESTION:
{question if question.strip() else "Please read all Maths questions from the attached practice photo and solve them step by step."}
"""
                contents = [prompt_text]
                if uploaded_img:
                    contents.append(
                        types.Part.from_bytes(
                            data=uploaded_img.getvalue(),
                            mime_type=uploaded_img.type or "image/jpeg",
                        )
                    )

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=contents,
                )
                st.markdown("### Jawab:")
                st.markdown(response.text)
            except Exception as e:
                st.error(f"Error aaya: {e}")
