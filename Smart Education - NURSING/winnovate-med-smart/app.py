# app.py - Winnovate Med Smart backend (Flask)
# Run: python app.py  then open http://127.0.0.1:5000

# os is used to build file paths and check if files exist
import os

# json is used to save and load the approved scenarios
import json

# Flask runs the web server, request reads what the page sends,
# jsonify sends data back to the page
from flask import Flask, request, jsonify

# load_dotenv reads the settings saved in the .env file
from dotenv import load_dotenv

# Load the .env file first
# This must run before importing ai, otherwise the API key is not found
load_dotenv()

# ai is our own file that talks to the AI API
import ai

# Create the Flask app
# The page (index.html) is kept in the static folder
app = Flask(__name__, static_folder="static", static_url_path="")

# This is where the approved scenarios are saved
CASES_FILE = os.path.join(os.path.dirname(__file__), "data", "cases.json")


# ---------- saved scenarios (approved by the instructor) ----------

# This method reads all the saved scenarios from the file
def loadCases():

    # If no scenario has been saved yet, return an empty dictionary
    if not os.path.exists(CASES_FILE):
        return {}

    # Open the file and turn the JSON into a dictionary
    with open(CASES_FILE, encoding="utf-8") as casesFile:
        return json.load(casesFile)


# This method writes all the scenarios back into the file
def saveCases(savedCases):

    # Create the data folder if it does not exist yet
    os.makedirs(os.path.dirname(CASES_FILE), exist_ok=True)

    # Save the scenarios as JSON
    # indent=2 makes the file easy to read
    with open(CASES_FILE, "w", encoding="utf-8") as casesFile:
        json.dump(savedCases, casesFile, indent=2)


# ---------- pages ----------

# This route opens the main page
@app.get("/")
def home():
    return app.send_static_file("index.html")


# This route tells the page whether the AI is connected
# The page uses it to show "AI connected" or "Offline" in the header
@app.get("/api/health")
def health():
    return jsonify(live=ai.isLive(), model=ai.MODEL if ai.isLive() else None)


# This route sends all the saved scenarios to the page
@app.get("/api/cases")
def getCases():
    return jsonify(loadCases())


# This route saves a new scenario after the instructor approves it
@app.post("/api/cases")
def addCase():

    # Read the scenario the page sent
    requestData = request.get_json()

    # Load the old scenarios and add the new one
    savedCases = loadCases()
    savedCases[requestData["key"]] = requestData["case"]

    # Save everything back to the file
    saveCases(savedCases)

    # Tell the page it worked and how many scenarios we now have
    return jsonify(ok=True, count=len(savedCases))


# ---------- AI patient: reply in character + detect nursing actions ----------

# This route makes the AI reply as the patient
# It also checks which nursing actions the student just did
@app.post("/api/patient")
def patient():

    # Read what the page sent (the case, the conversation, steps done)
    requestData = request.get_json()
    patientCase = requestData["case"]

    # Check if this is a clinical case or a communication case
    isClinical = requestData["kind"] == "clinical"
    patientRole = ("patient in a nursing education simulation" if isClinical
                   else "person in a nursing communication-skills simulation")

    # Tell the AI who it is and how it should talk
    systemPrompt = (f"You are role-playing a {patientRole}. Stay in character as {patientCase['name']}. "
                    "Speak like a real person: 1 to 3 short sentences, no medical jargon, "
                    "never give clinical advice or name a diagnosis. Reply ONLY with JSON.")

    # List the facts the patient can reveal, one per line
    caseFacts = "\n".join(f"- [{action['id']}] {action['label']}: \"{action['say']}\""
                          for action in patientCase["actions"])

    # Put the whole conversation together, one message per line
    conversation = "\n".join(f"{message['role']}: {message['text']}" for message in requestData["log"])

    # Build the full task for the AI
    # If the patient is getting worse, we tell the AI to show it
    userPrompt = (f"Case: {patientCase['title']}. {patientCase.get('setting', '')}\n"
                  f"Facts and reactions you may reveal only when the student's message earns them:\n{caseFacts}\n"
                  f"{'You are getting worse: show it.' if requestData.get('worsening') else ''}\n"
                  f"Steps already done: {', '.join(requestData['done']) or 'none'}.\n"
                  f"Conversation so far:\n{conversation}\n"
                  'Return {"reply":"what you say next","actions":["ids the student\'s LAST message performed"]}')

    # Ask the AI and send its reply back to the page
    # If the AI fails, the page falls back to keyword mode
    try:
        return jsonify(ai.ask(systemPrompt, userPrompt, wantJson=True))
    except Exception as error:
        return jsonify(error=str(error)), 503


# ---------- scenario generator ----------

# This route asks the AI to write a new clinical case
@app.post("/api/scenario")
def scenario():

    # Read the topic, setting and student level from the page
    requestData = request.get_json()

    # Tell the AI what kind of writer it is
    systemPrompt = ("You write realistic clinical simulation cases for nursing schools in Canada. "
                    "Always use a fictional patient. Vitals must fit the condition. Reply ONLY with JSON.")

    # Tell the AI exactly what to write and the format to use
    userPrompt = (f"Create a case for {requestData['level']} nursing students. "
                  f"Topic: {requestData['topic']}. Setting: {requestData['setting']}.\n"
                  'Return {"title":"short title","patient":"fictional name, age","history":"2 sentences",'
                  '"opening":"what the patient first says, in their own words",'
                  '"vitals":{"hr":0,"sbp":0,"dbp":0,"rr":0,"spo2":0,"temp":0},'
                  '"actions":[{"label":"expected nursing action","say":"what the patient says when the student does it","critical":true}],'
                  '"worse":["2 lines the patient says as they deteriorate"],'
                  '"debrief":["3 debrief questions"]}\n'
                  "Give 4 or 5 actions, exactly 2 of them critical.")

    # Ask the AI for the new case
    try:
        newCase = ai.ask(systemPrompt, userPrompt, wantJson=True)
    except Exception as error:
        return jsonify(error=str(error)), 503

    # Check the vitals so a bad AI answer does not break the page
    # If a vital is missing, we use a normal default value instead
    caseVitals = newCase.get("vitals") or {}
    defaultVitals = [("hr", 100), ("sbp", 110), ("dbp", 70), ("rr", 20), ("spo2", 95), ("temp", 37)]
    newCase["vitals"] = {name: float(caseVitals.get(name) or default) for name, default in defaultVitals}

    # Keep only actions that have a label, and at most 5 of them
    newCase["actions"] = [action for action in newCase.get("actions", []) if action.get("label")][:5]

    # Send the new case back to the page
    return jsonify(newCase)


# ---------- short write-ups for the instructor ----------

# Every write-up uses the same instructor role
INSTRUCTOR_PROMPT = "You are a nursing clinical instructor. Write plain text only, no markdown."


# This route writes feedback, study plans, evaluations and group summaries
@app.post("/api/write")
def write():

    # Read what the page sent and which task it wants
    requestData = request.get_json()
    taskName = requestData.get("task")

    # Feedback for a student after a simulation
    if taskName == "feedback":
        conversation = "\n".join(f"{message['role']}: {message['text']}" for message in requestData["log"])
        userPrompt = (f"Write concise, encouraging, specific feedback (under 130 words, three short paragraphs: "
                      f"what went well, what to improve, one thing to practise next) "
                      f"after the simulation \"{requestData['title']}\".\n"
                      f"Steps done: {'; '.join(requestData['did']) or 'none'}. "
                      f"Steps missed: {'; '.join(requestData['missed']) or 'none'}.\n"
                      f"Transcript:\n{conversation}")

    # One-week study plan based on the student's weakest scores
    elif taskName == "plan":
        studentScores = ", ".join(f"{competency}: {score}%" for competency, score in requestData["scores"].items())
        userPrompt = (f"Write a one-week study plan (4 short lines starting with \"- \", under 90 words) for student "
                      f"{requestData['name']} with competency scores: {studentScores}. "
                      "Focus on the two weakest areas using simulation practice.")

    # Turn the instructor's shift notes into an evaluation
    elif taskName == "evaluation":
        userPrompt = (f"Turn these shift notes into a competency evaluation (under 160 words) "
                      f"for student {requestData['name']}, "
                      "with headings: Strengths, Areas for improvement, Goal for next shift. "
                      f"Do not invent events not in the notes. Notes: {requestData['notes']}")

    # Summary of the whole group for the placement coordinator
    elif taskName == "summary":
        userPrompt = ("Summarise this clinical group's progress for the placement coordinator in under 110 words: "
                      "progress on hours, the main class-wide weakness, and which students need extra support.\n"
                      + requestData["data"])

    # If the page asks for a task we don't know, send an error
    else:
        return jsonify(error="unknown task"), 400

    # Ask the AI to write it and send the text back to the page
    try:
        return jsonify(text=ai.ask(INSTRUCTOR_PROMPT, userPrompt))
    except Exception as error:
        return jsonify(error=str(error)), 503


# Start the server when we run python app.py
# debug=True restarts the server by itself when we save changes
if __name__ == "__main__":
    app.run(debug=True)