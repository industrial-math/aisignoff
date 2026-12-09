#!/bin/bash
# docs/history.md: "A group of boxes with none ticked declares nothing." Contract 4.3: A boxes with none ticked are A0.
# An untouched template therefore declares A0 only, which is a partial declaration (5.4), not "nothing".
cd "$(dirname "$0")"; source lib.sh
grep -n 'none ticked' /workspace/python/aisignoff/docs/history.md
new_repo f9; printf 'Quick fix (#3)\n\n- [ ] **G0** a\n- [ ] **G3** b\n- [ ] **H0** c\n- [ ] **H1** d\n- [ ] **A0** e\n- [ ] **A1** f. Model, if not one of the above:\n' > f9_msg.txt
land f9 f9_msg.txt; landed_result f9
