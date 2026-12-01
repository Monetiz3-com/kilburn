A model's answer that merely mentioned "authentication required" or "usage limit" (a task about login or rate limits
prints them) was read as a wait: it held a whole model side and told the owner the AI was signed out. A wait is now read
from the tool's own error lines only: its stderr and a JSON result marked as an error, never the words of the answer.
