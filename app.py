import os
import json
import re
import streamlit as st
from groq import Groq

st.set_page_config(page_title="AI Quiz Generator", page_icon="📝", layout="centered")

st.title("📝 AI Quiz Generator")
st.write("Create a multiple-choice quiz on any topic using Groq AI.")

# Add GROQ_API_KEY in Streamlit Secrets or as an environment variable.
api_key = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))

with st.sidebar:
    st.header("Quiz settings")
    topic = st.text_input("Topic", placeholder="e.g. Python basics")
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"])
    number_of_questions = st.slider("Number of questions", 3, 15, 5)
    generate = st.button("Generate quiz", type="primary", use_container_width=True)

if not api_key:
    st.info(
        "Add your Groq API key to run the app. Create a key at "
        "https://console.groq.com/keys, then add GROQ_API_KEY to a "
        "local .env/environment variable or Streamlit Secrets."
    )

def extract_json(text):
    """Extract a JSON array from the model response."""
    cleaned = re.sub(r"```(?:json)?|```", "", text).strip()
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("The AI did not return a valid JSON quiz. Please try again.")
    return json.loads(cleaned[start:end + 1])

if generate:
    if not topic.strip():
        st.warning("Please enter a topic first.")
    elif not api_key:
        st.error("Please add your Groq API key first.")
    else:
        try:
            client = Groq(api_key=api_key)

            prompt = f"""
Create exactly {number_of_questions} multiple-choice quiz questions about:
{topic}

Difficulty: {difficulty}

Return ONLY a valid JSON array. Do not use Markdown or add text outside JSON.
Each array item must have this exact structure:
{{
  "question": "Question text",
  "options": {{
    "A": "First option",
    "B": "Second option",
    "C": "Third option",
    "D": "Fourth option"
  }},
  "answer": "A",
  "explanation": "Brief explanation of why the answer is correct"
}}

Rules:
- Provide exactly four options per question.
- The answer must be one of A, B, C, or D.
- Make questions clear, accurate, and non-repetitive.
- Make distractor options plausible.
"""
            with st.spinner("Generating your quiz..."):
                response = client.chat.completions.create(
                    model="openai/gpt-oss-20b",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a careful quiz creator. Return valid JSON only."
                        },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.4,
                    max_tokens=4000,
                )

            quiz = extract_json(response.choices[0].message.content)

            if len(quiz) != number_of_questions:
                st.warning(
                    f"The model returned {len(quiz)} questions instead of "
                    f"{number_of_questions}. You can still attempt the quiz."
                )

            st.session_state["quiz"] = quiz
            st.session_state["quiz_topic"] = topic.strip()
            st.session_state["submitted"] = False

        except Exception as error:
            st.error(f"Could not generate the quiz: {error}")
            st.caption("Check your API key, internet connection, and Groq model availability.")

quiz = st.session_state.get("quiz")
if quiz:
    st.divider()
    st.subheader(f"Quiz: {st.session_state.get('quiz_topic', 'Your topic')}")
    st.caption(f"{len(quiz)} questions · Select one answer for each question.")

    with st.form("quiz_form"):
        user_answers = {}
        for index, item in enumerate(quiz, start=1):
            st.markdown(f"**Q{index}. {item['question']}**")
            options = item["options"]
            choice = st.radio(
                "Choose your answer:",
                options=list(options.keys()),
                format_func=lambda key, opts=options: f"{key}. {opts[key]}",
                key=f"answer_{index}",
                index=None,
            )
            user_answers[index] = choice
            st.write("")

        submitted = st.form_submit_button("Submit answers", type="primary")

    if submitted:
        score = 0
        for index, item in enumerate(quiz, start=1):
            if user_answers[index] == item["answer"]:
                score += 1

        st.session_state["submitted"] = True
        st.session_state["score"] = score
        st.session_state["user_answers"] = user_answers

    if st.session_state.get("submitted"):
        score = st.session_state["score"]
        total = len(quiz)
        st.subheader("Your result")
        st.metric("Score", f"{score} / {total}")
        st.progress(score / total if total else 0)

        for index, item in enumerate(quiz, start=1):
            selected = st.session_state["user_answers"].get(index)
            correct = item["answer"]
            if selected == correct:
                st.success(f"Q{index}: Correct")
            else:
                st.error(f"Q{index}: Incorrect — correct answer: {correct}")

            st.write(f"**Correct answer:** {correct}. {item['options'][correct]}")
            st.write(f"**Explanation:** {item.get('explanation', 'No explanation provided.')}")
            st.divider()

        if st.button("Create another quiz"):
            st.session_state.pop("quiz", None)
            st.session_state["submitted"] = False
            st.rerun()
