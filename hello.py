from dotenv import load_dotenv
load_dotenv()

from langchain.chat_models import init_chat_model

llm = init_chat_model("anthropic:claude-haiku-5-5")
print(llm.invoke("Say hello in five words.").content)
