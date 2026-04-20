from . import prompts
from utils import llmcaller as call
from utils import json_parser as jp
import re

class CallerAgent:
    def __init__(self, **call_args):
        self.job_description = call_args.get("job_description", "")
        self.analysis = call_args.get("analysis", "")
        self.business_prompt = call_args.get("business_prompt", "")
        self.conversation_history = call_args.get("conversation_history", "")
        self.questions = None
    
    def generate_questions(self):
        if not self.job_description or not self.analysis:
            return {
                "status": "error",
                "message": "Job description and analysis are required to generate questions.",
                "questions": []
            }
        
        prompt = prompts.QUESTIONS_GENERATION_PROMPT.format(
            job_description=self.job_description,
            analysis=self.analysis,
            business_prompt=self.business_prompt
        )
        response = call.call_bedrock(prompt)
        resp = jp.parse_json_response(response)

        questions = resp.get("questions", [])
        if not questions:
            return {
                "status": "error",
                "message": "Failed to generate questions.",
                "questions": []
            }
        
        self.questions = questions
        return {
            "status": "success",
            "message": "Questions generated successfully.",
            "questions": questions
        }
    
    def conduct_interview(self):
        if not self.job_description or not self.analysis or not self.questions:
            return {
                "status": "error",
                "message": "Job description, analysis, and questions are required to conduct interview.",
                "conversation": ""
            }
        
        conv_hist = ""
        for conv in self.conversation_history:
            conv_hist += f"{conv['role']}: {conv['content']}\n"

        prompt = prompts.TELEPHONIC_CONVERSATION_PROMPT.format(
            job_description=self.job_description,
            analysis=self.analysis,
            business_prompt=self.business_prompt,
            conversation_history=conv_hist,
            questions="\n".join(self.questions)
        )
        response = call.call_bedrock(prompt)
        print("Agent response","=="*50)
        print(response)

        conversation = ""
        match = re.search(r"<text>(.*?)</text>", response, re.DOTALL)
        if match:
            conversation = match.group(1).strip()
        if not conversation:
            return {
                "status": "error",
                "message": "No agent response",
                "conversation": ""
            }
        return {
            "status": "success",
            "message": "Interview conducted successfully.",
            "conversation": conversation
        }
