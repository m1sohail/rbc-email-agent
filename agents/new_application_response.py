import random
import string
from agents.state import EmailState
from agents.llm import llm
from langchain_core.messages import HumanMessage

def generate_application_id():
	return ''.join(random.choices(string.digits, k=6))

def new_application_response(state: EmailState):
	if state.get('documents_validated'):
		app_id = generate_application_id()
		state['application_id'] = app_id
		prompt = (
			f"You are a professional mortgage agent. "
			f"A customer has submitted a new mortgage application and attached their financial documents. "
			f"Generate a friendly, professional response confirming receipt, providing their new application ID ({app_id}), and stating that processing will take up to 10 days. "
			f"Personalize the message using the customer's name if possible from the email: {state.get('email', '')}"
		)
		response = llm.invoke([HumanMessage(content=prompt)])
		state['new_application_response'] = response.content if hasattr(response, 'content') else str(response)
	else:
		prompt = (
			"You are a professional mortgage agent. "
			"A customer has submitted a new mortgage application but did not attach financial documents. "
			"Generate a friendly, professional response asking them to attach their financial documents (e.g., financial_documents.pdf) to proceed. "
			"Personalize the message using the customer's name if possible from the email: " + state.get('email', '')
		)
		response = llm.invoke([HumanMessage(content=prompt)])
		state['new_application_response'] = response.content if hasattr(response, 'content') else str(response)
	return state
