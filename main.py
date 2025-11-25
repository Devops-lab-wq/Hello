import streamlit as st
import google.generativeai as genai
import PyPDF2
from pptx import Presentation
import json
import time
#modify code
#secreenshot of conflict resolution
#screenshot of merged PR
def extract_text_from_pdf(file):
    """Extracts text from an uploaded PDF file."""
    try:
        pdf_reader = PyPDF2.PdfReader(file)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception as e:
        st.error(f"Error reading PDF file: {e}")
        return None

def extract_text_from_pptx(file):
    """Extracts text from an uploaded PowerPoint (PPTX) file."""
    try:
        pres = Presentation(file)
        text = ""
        for slide in pres.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text += shape.text + "\n"
        return text
    except Exception as e:
        st.error(f"Error reading PowerPoint file: {e}")
        return None

def generate_educational_content(lecture_text, api_key):
    """
    Generates educational content using the Google Gemini API, now with robust JSON cleaning.
    """
    if not lecture_text:
        return None
        
    try:
        genai.configure(api_key=api_key)
        
        
        system_prompt = """
        You are an expert educational assistant. Your task is to process the provided lecture text 
        and generate a structured JSON object containing three key components:
        1.  'summary_notes': A concise, well-organized summary of the main topics. Use markdown for formatting.
        2.  'quiz': An array of exactly 10 diverse questions (Multiple-Choice, True/False, Short Answer) to test understanding. Each question object must include: 'type', 'question', 'answer', and a brief 'explanation'. For 'mcq' types, also include an 'options' array.
        3.  'flashcards': An array of key terms and their definitions.
        
        Respond ONLY with the valid JSON object itself, without any surrounding text, explanations, or markdown fences.
        """

        generation_config = {
            "temperature": 0.7,
            "top_p": 1,
            "top_k": 1,
            "max_output_tokens": 8192,
            "response_mime_type": "application/json",
        }
        
        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            generation_config=generation_config,
            system_instruction=system_prompt
        )

        response = model.generate_content(lecture_text)
        
        raw_response_text = response.text
        json_start_index = raw_response_text.find('{')
        json_end_index = raw_response_text.rfind('}')
        
        if json_start_index != -1 and json_end_index != -1:
            json_string = raw_response_text[json_start_index:json_end_index+1]
            return json.loads(json_string)
        else:
            st.error("Could not find a valid JSON object in the AI's response.")
            st.text_area("Raw AI Response:", raw_response_text, height=150)
            return None

    except json.JSONDecodeError as e:
        st.error(f"Failed to parse the JSON response from the API: {e}")
        st.text_area("Problematic AI Response:", response.text if 'response' in locals() else "No response object.", height=150)
        return None
    except Exception as e:
        st.error(f"An error occurred with the Gemini API: {e}")
        time.sleep(2)
        return None



st.set_page_config(page_title="EduGen Assistant", layout="wide", initial_sidebar_state="expanded")

st.title("📚 EduGen: AI Quiz & Notes Generator")
st.markdown("Upload your lecture materials (PDF or PowerPoint) to automatically generate summary notes, quizzes, and flashcards.")


api_key = 'AIzaSyAbkz468NX1jOdJ2Rfxx0TzwCIFUdwUCVg'

# --- Sidebar ---
with st.sidebar:
    st.markdown("---")
    st.header("📤 Upload Lecture Material")
    uploaded_file = st.file_uploader(
        "Choose a PDF or PowerPoint file",
        type=["pdf", "pptx"]
    )

# --- Main Content ---
if uploaded_file is not None:
    st.header("📄 Uploaded Lecture Content")
    
    with st.spinner('Extracting text from your document...'):
        if uploaded_file.type == "application/pdf":
            extracted_text = extract_text_from_pdf(uploaded_file)
        else:
            extracted_text = extract_text_from_pptx(uploaded_file)

    if extracted_text:
        with st.expander("Click to view the full extracted text"):
            st.text_area("", extracted_text, height=250)

        if st.button("✨ Generate Study Materials", type="primary", use_container_width=True):
            if not api_key:
                st.error("Please enter your Gemini API key in the sidebar to proceed.")
            else:
                with st.spinner("🤖 The AI is working its magic... Please wait..."):
                    generated_content = generate_educational_content(extracted_text, api_key)

                    if generated_content:
                        st.session_state.clear() # Clear old data
                        st.session_state.summary = generated_content.get("summary_notes")
                        st.session_state.quiz = generated_content.get("quiz")
                        st.session_state.flashcards = generated_content.get("flashcards")
                        st.session_state.generated = True
                    else:
                        st.error("Failed to generate content. Please check the file or API key and try again.")
else:
    st.info("Upload a file in the sidebar to get started!")

if 'generated' in st.session_state and st.session_state.generated:
    st.markdown("---")
    st.header("💡 Your Custom Study Materials")

    # --- CHANGE #2: Logic to remember the active tab ---
    if 'active_tab' not in st.session_state:
        st.session_state.active_tab = "Notes" # Default tab

    # Create tabs and handle which one is active
    tab1, tab2, tab3 = st.tabs(["📝 Summary Notes", "🧠 Interactive Quiz", "📇 Flashcards"])

    with tab1:
        if st.session_state.summary:
            st.markdown(st.session_state.summary)
        else:
            st.warning("Could not generate summary notes.")

    with tab2:
        st.subheader("Interactive Quiz")
        if st.session_state.quiz:
            for i, q in enumerate(st.session_state.quiz):
                # Unique key for each question's answer in the session state
                answer_key = f"user_answer_{i}"

                st.markdown(f"*Question {i+1}: {q['question']}*")
                
                # Display the appropriate input widget based on question type
                if q['type'] == 'mcq':
                    user_selection = st.radio("Options:", q['options'], key=f"mcq_{i}", index=None)
                elif q['type'] == 'true_false':
                    # Ensure options are strings for consistent comparison
                    options = [str(True), str(False)]
                    user_selection = st.radio("Options:", options, key=f"tf_{i}", index=None)
                else: # short_answer
                    user_selection = st.text_input("Your answer:", key=f"sa_{i}")

                # --- CHANGE #3: Immediate feedback logic ---
                # Check if the user has provided an answer
                if user_selection:
                    # Compare user's answer with the correct answer (case-insensitive for strings)
                    correct_answer_str = str(q['answer'])
                    user_selection_str = str(user_selection)
                    
                    if user_selection_str.lower() == correct_answer_str.lower():
                        st.success("✅ Correct! Great job.", icon="🎉")
                    else:
                        st.error(f"❌ Incorrect. The correct answer is: *{q['answer']}*", icon="🤔")
                    
                    # Always show the explanation after an answer is given
                    st.info(f"*Explanation:* {q['explanation']}", icon="💡")
                
                st.markdown("---")
        else:
            st.warning("Could not generate a quiz.")

    with tab3:
        if st.session_state.flashcards:
            for i, card in enumerate(st.session_state.flashcards):
                st.markdown(f"*Term:* {card['term']}")
                with st.expander("Show Definition"):
                    st.markdown(f"> {card['definition']}")
                st.markdown("---")
        else:
            st.warning("Could not generate flashcards.")