# Contributing

Use Python 3.12 and a local virtual environment. Run the tests, smoke and CLI gate. Add synthetic cases with explicit rubrics and separate supplied outputs. Changing scoring behavior should increment the scorer version; changing the model prompt should increment prompt version. Avoid real personal data and secrets. Document which benchmark results are fixtures versus real model predictions. Do not commit local databases or credentials.
