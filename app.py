import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="My Maths Study Bot", page_icon="📐", layout="centered")
st.title("📐 My Personal Maths Study Bot")
st.write("Aapki PDF ke asli pages (equations + scanned images) dekh kar exact jawab!")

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
            st.session_state.pop("uploaded_pdf_refs", None)
            st.success(f"{len(new_pdfs)} PDF(s) save ho gayi!")
            st.rerun()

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

pdf_paths = find_pdf_paths()

if not pdf_paths:
    st.warning("Abhi koi PDF nahi mili. Left sidebar se apni Maths PDF upload karein.")
else:
    with st.expander(f"📚 Saved Knowledge Base ({len(pdf_paths)} PDFs)", expanded=False):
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

st.subheader("2. Ya Apna Maths Sawal Likhein (Optional)")
question = st.text_area(
    "Sawal yahan likhein:",
    placeholder="Maslan: Photo mein diye gaye integrals ko PDF mein dhoond kar samjhao",
    height=90,
)

if st.button("PDF Mein Jawab Dhoondein", type="primary"):
    if not api_key:
        st.warning("Pehle API key Secrets mein ya sidebar mein paste karein.")
    elif not pdf_paths:
        st.warning("Pehle kam az kam 1 Maths PDF upload karein.")
    elif not uploaded_img and not question.strip():
        st.warning("Kam az kam koi sawal likhein ya photo upload karein.")
    else:
        with st.spinner("Poori PDF aur photo ko visually scan kar raha hoon (pehli baar 15-30 sec lagenge)..."):
            try:
                client = genai.Client(api_key=api_key)

                # PDFs ko Gemini Vision ke liye upload karke session mein cache karna
                cache_key = tuple((p, os.path.getmtime(p)) for p in pdf_paths)
                if st.session_state.get("pdf_cache_key") != cache_key:
                    refs = []
                    for p in pdf_paths:
                        uploaded_ref = client.files.upload(file=p)
                        refs.append((os.path.basename(p), uploaded_ref))
                    st.session_state["pdf_cache_key"] = cache_key
                    st.session_state["uploaded_pdf_refs"] = refs

                pdf_refs = st.session_state["uploaded_pdf_refs"]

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
You are a precise Maths tutor. Answer the user's question(s) STRICTLY from the attached PDF file(s) above by visually reading EVERY page, including scanned pages, integrals, fractions, symbols, and handwritten solutions.

Rules:
1. {lang_rule}
2. If a practice photo is attached below, carefully read ALL Maths questions from the photo first and list each question clearly.
3. For every question, visually search the attached PDF file(s) for the EXACT matching question, similar worked example, or solution.
4. Always cite the exact **PDF name** and **Page number** (as visible in the PDF page order).
5. Present the step-by-step solution cleanly using LaTeX equations ($...$ or $$...$$).
6. If a specific question truly does NOT appear anywhere in the attached PDF pages, clearly state: "Maazrat, is sawal ka jawab aapki PDFs mein nahi mila." Do NOT invent answers from outside the PDFs.

USER QUESTION:
{question if question.strip() else "Please read all Maths questions from the attached practice photo and find their exact solutions inside the attached PDF file(s)."}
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

                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=contents,
                )
                st.markdown("### Jawab:")
                st.markdown(response.text)
            except Exception as e:
                st.session_state.pop("pdf_cache_key", None)
                st.error(f"Error aaya: {e}")
