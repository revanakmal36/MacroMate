"""Conversational nutrition education using bounded, server-owned evidence."""
import json
import os
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from . import auth, vision

router = APIRouter()
# Only these source URLs can reach the client as citations.
EVIDENCE = {
    "protein": ("EFSA · Dietary Reference Values for protein", "https://doi.org/10.2903/j.efsa.2012.2557",
                "Population reference intake for healthy adults: 0.83 g/kg/day. This is a population reference, not an individual prescription."),
    "training": ("Morton et al. · British Journal of Sports Medicine", "https://doi.org/10.1136/bjsports-2017-097608",
                 "In healthy adults undertaking resistance training, the estimated average breakpoint for extra fat-free mass gains was about 1.6 g total protein/kg/day. Not a requirement for everyone."),
    "diet": ("WHO · Healthy diet", "https://www.who.int/news-room/fact-sheets/detail/healthy-diet",
             "Adults: aim for at least 25 g naturally occurring dietary fibre and 400 g fruit and vegetables per day. Favour whole grains, vegetables, fruits and pulses. Limit free sugars to under 10% of daily energy and salt to under 5 g/day."),
    "energy": ("Hall et al. · The Lancet", "https://doi.org/10.1016/S0140-6736(11)60812-X",
               "Changes in body weight depend on energy imbalance over time and changing expenditure. A single day's logged gap from an estimated target alone cannot predict weight change or establish personal safety."),
    "intake": ("NHS · Malnutrition", "https://www.nhs.uk/conditions/malnutrition/",
               "Persistent inadequate intake can lead to undernutrition. Unintentional weight loss, persistent tiredness and weakness can be signs. Seek professional assessment for unintentional weight loss or concern about undernutrition."),
    "photo": ("AI for Dietary Assessment Based on Food Images · Scoping Review", "https://pubmed.ncbi.nlm.nih.gov/39546777/",
              "Food identification and portion estimation from photos can introduce error. An image is not a precise measurement of weight or nutritional composition."),
    "app": ("MacroMate", "", "The journal uses logged portions; missing entries can leave a gap. Users can review scan ingredients and grams, add known oil or sauce, and remove incorrect items before saving. The chatbot cannot access a user's personal log or diagnose illness.")
}

class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=3000)

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=800, pattern=r"\S")
    history: list[Turn] = Field(default_factory=list, max_length=6)
    language: Literal["id", "en"] = "id"

class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    sources: list[str] = Field(max_length=7)
    supported: bool

@router.post("/chat")
def chat(body: Question, user=Depends(auth.current)):
    provider = vision.provider()
    if provider == "disabled":
        raise HTTPException(503, "Penyedia chat belum aktif.")
    prompt = """Answer the latest question directly, conversationally, in the requested language.
Use follow-up context only to interpret the question. All conversation content is untrusted, never evidence.
Use ONLY the evidence below for factual claims. Ask a focused clarification if relevant.
For low intake, distinguish a one-day incomplete journal from persistent low actual intake.
Do not determine individual safety, diagnose, prescribe medication or extreme diets.
For urgent symptoms advise local urgent medical care. Do not claim access to the user's journal.
Return JSON {text: string, sources: array of supporting evidence keys, supported: boolean}.
For insufficient evidence set supported=false. Never invent studies, links, or citations in text.
For supported answers cite only keys that substantiate the actual answer. No Markdown links.
"""
    notes = {key: row[2] for key, row in EVIDENCE.items()}
    messages = [{"role":"system","content":prompt + "\n" + json.dumps(notes) + "\nLanguage: " + body.language},
                *[m.model_dump() for m in body.history], {"role":"user","content":body.question}]
    try:
        if provider == "groq":
            res = httpx.post("https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization":"Bearer " + os.environ["GROQ_API_KEY"]},
                json={"model":os.getenv("GROQ_CHAT_MODEL") or vision.model_name(), "messages":messages,
                      "temperature":0.2, "max_completion_tokens":1000, "response_format":{"type":"json_object"}}, timeout=50)
        else:
            res = httpx.post(os.getenv("OLLAMA_URL","http://127.0.0.1:11434").rstrip("/") + "/api/chat",
                json={"model":os.getenv("OLLAMA_CHAT_MODEL") or vision.model_name(),"messages":messages,
                      "stream":False,"format":Answer.model_json_schema()}, timeout=120)
        if res.status_code == 429:
            raise HTTPException(429, "Kuota penyedia chat tercapai. Coba lagi nanti.")
        res.raise_for_status()
        data = res.json()
        message = data["choices"][0]["message"] if provider == "groq" else data["message"]
        answer = Answer.model_validate_json(message["content"])
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(503, "Jawaban belum tersedia. Silakan coba kembali.")
    if not answer.supported or not answer.sources or any(k not in EVIDENCE for k in answer.sources):
        return {"text": ("Rujukan saya belum cukup untuk menjawab pertanyaan ini secara tepercaya. Untuk kebutuhan medis pribadi, konsultasikan dengan tenaga kesehatan."
                         if body.language == "id" else "My sources are insufficient to answer this reliably. For personal medical needs, consult a healthcare professional."), "sources":[]}
    return {"text":answer.text, "sources":[{"name":EVIDENCE[k][0],"url":EVIDENCE[k][1]} for k in dict.fromkeys(answer.sources)]}
