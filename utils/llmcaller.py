import os
import boto3
import json
from dotenv import load_dotenv

load_dotenv()


def call_bedrock(prompt):
    client = boto3.client(
        service_name = "bedrock-runtime",
        region_name = "ap-south-1", #"us-east-1",
        aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
    )
    MODEL_ID = os.getenv("BEDROCK_NOVA_MODEL_ID")
    try:
        # response = client.converse(
        #     modelId = MODEL_ID,
        #     messages=[
        #         {
        #             "role": "user",
        #             "content": [
        #                 {"text": prompt}
        #             ]
        #         }
        #     ],
        #     inferenceConfig={
        #         "maxTokens": 1000,
        #         "temperature": 0.7,
        #         "topP": 0.9
        #     }
        # )
        # output_text = response["output"]["message"]["content"][0]["text"]
        # return output_text
        streaming_response = client.converse_stream(
            modelId = MODEL_ID,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"text": prompt}
                    ]
                }
            ],
            inferenceConfig={
                "maxTokens": 1000,
                "temperature": 0.7,
                "topP": 0.9
            }
        )
        output_text = ""
        for chunk in streaming_response["stream"]:
            if "contentBlockDelta" in chunk:
                text = chunk["contentBlockDelta"]["delta"]["text"]
                # print(text, end="")
                output_text += text
        
        return output_text

    except Exception as e:
        print("Error:", str(e))
        return None


# output = call_bedrock("advantages of green tea")
# print(output)