# Attribution

IssuePilot is an **original implementation**. No code, prompts, configs, documentation, logos, or assets were copied from upstream projects.

Inspiration:

* [SWE-agent](https://github.com/SWE-agent/SWE-agent) by John Yang, Carlos E. Jimenez, et al. — MIT License, Copyright (c) 2024 John Yang, Carlos E. Jimenez, Alexander Wettig, Shunyu Yao, Karthik Narasimhan, Ofir Press.
  * We were inspired by the high-level idea: "an LLM that inspects a repository, edits files, and runs tests."
  * We did **not** reuse its source in `sweagent/`, prompts in `config/`, docs, or `assets/`.
  * If you reuse SWE-agent code in the future, you must retain its MIT copyright notice above in all copies/substantial portions.

IssuePilot differences (intentionally distinct):

* Narrow scope: small Python / Flask bug fixes only.
* Own tool protocol: JSON `read_file | list_files | edit_file | run_tests | finish`.
* Own planner loop in `issuepilot/planner.py`, sandbox test runner in `issuepilot/testrunner.py`.
* Original docs, examples, and tests.

If IssuePilot ever incorporates upstream snippets, they will be listed here with file, source URL, license, and modifications.
