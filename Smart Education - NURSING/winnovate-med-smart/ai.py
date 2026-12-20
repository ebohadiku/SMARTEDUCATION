# ai.py - this file is the only place that talks to the AI API
# It works with any OpenAI-compatible API (OpenAI, Groq, Gemini, OpenRouter...)

# os is used to read the settings saved in the .env file
import os

# re is used to find the JSON part inside the AI's reply
import re

# json is used to turn the AI's text reply into a Python dictionary
import json

# OpenAI is the client we use to send messages to the AI
from openai import OpenAI

# Read the API key from the .env file
API_KEY = os.getenv("AI_API_KEY")

# Read the API address (left empty means we use OpenAI)
BASE_URL = os.getenv("AI_BASE_URL") or None

# Read the model name, or use gpt-4o-mini if none is given
MODEL = os.getenv("AI_MODEL", "gpt-4o-mini")

# Create the AI client only if we have a key
# If there is no key, aiClient stays None and the app runs in keyword mode
aiClient = OpenAI(api_key=API_KEY, base_url=BASE_URL) if API_KEY else None


# This method checks whether the AI is connected
def isLive():

    # If the client was created, the AI is ready to use
    return aiClient is not None


# This method sends a message to the AI and returns its reply
# systemPrompt = tells the AI who it is and how to behave
# userPrompt = the actual question or task
# wantJson = True if we want the reply back as a dictionary
def ask(systemPrompt, userPrompt, wantJson=False):

    # If there is no key, stop here
    # The page will then fall back to keyword mode
    if aiClient is None:
        raise RuntimeError("AI_API_KEY is not set")

    # Send both prompts to the AI and wait for the reply
    # temperature 0.7 makes the replies a bit varied, not robotic
    aiResponse = aiClient.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": systemPrompt},
                  {"role": "user", "content": userPrompt}],
        temperature=0.7,
    )

    # Take the text out of the reply and remove extra spaces
    replyText = aiResponse.choices[0].message.content.strip()

    # If we only need plain text, return it as it is
    if not wantJson:
        return replyText

    # The AI sometimes wraps its JSON in ```json ... ```
    # So we search for the part that starts with { and ends with }
    jsonMatch = re.search(r"\{[\s\S]*\}", replyText)

    # Turn the JSON text into a Python dictionary and return it
    return json.loads(jsonMatch.group(0) if jsonMatch else replyText)