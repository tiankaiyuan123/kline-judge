"""Export the real static judge instructions. Runtime data are appended per request."""
import json
from experts16 import RUBRIC,BASE,COMMON,FOCUS
from packet21 import GUIDE
from focus16 import ADVICE
print(json.dumps(dict(base=BASE,rubric=RUBRIC,common=COMMON,focus=FOCUS,measurements=GUIDE,
                      followup=ADVICE),ensure_ascii=False,indent=2))
