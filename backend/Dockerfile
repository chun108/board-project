FROM python:3.11-slim

# 로그를 버퍼링 없이 즉시 출력 → kubectl logs 에 바로 보임
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# 라이브러리 먼저 설치 (코드만 바뀌면 이 레이어는 캐시 재사용 → 빌드 빠름)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 5000

# [핵심] exec 형식(JSON 배열) → gunicorn이 PID 1로 '포그라운드' 실행, 컨테이너가 종료되지 않음
#  - --daemon 옵션 절대 넣지 않음 (백그라운드로 빠지면 PID 1 종료 → Exit 0 → CrashLoopBackOff)
#  - 0.0.0.0 바인딩 (127.0.0.1이면 Service에서 접근 불가)
#  - workers 1 + threads 4 : Prometheus 메트릭이 프로세스 1개에 모여 정확히 집계됨
#  - app:app = "app.py 파일" 안의 "app 변수"
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "30", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
