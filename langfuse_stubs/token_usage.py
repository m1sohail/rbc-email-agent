import os
import time
from dotenv import load_dotenv
from langfuse import Langfuse
# from langfuse.langfuse_integ import base_langfuse
# from langfuse.tokenizer import count_tokens

def track_tokens_and_latency(input_text, output_text, model_name, run_id):
    langfuse = base_langfuse
    start_time = time.time()
    # ... call your model here ...
    end_time = time.time()
    latency = end_time - start_time

    input_tokens = count_tokens(input_text)
    output_tokens = count_tokens(output_text)
    # cost = langfuse.calculate_cost(input_tokens, output_tokens, model=model_name)

    langfuse.log_run(
        run_id=run_id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency=latency,
        # cost=cost
    )
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency": latency,
        # "cost": cost
    }