FROM python:3.13-slim
COPY fan.py /fan.py
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import os,time; assert time.time()-os.path.getmtime('/tmp/alive') < 20"
ENTRYPOINT ["python", "/fan.py"]
