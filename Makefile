.PHONY: install data pipeline dashboard refresh test clean
install:    ; pip install -r requirements.txt
data:       ; python -m bpd.generate_data
pipeline:   ; python -m bpd.pipeline --generate --full-refresh
dashboard:  ; PYTHONPATH=. streamlit run app/dashboard.py
refresh:    ; python -m bpd.refresh --once
test:       ; pytest -q
clean:      ; rm -rf warehouse/*.sqlite data/raw/*.csv data/processed/* insights/*.md
