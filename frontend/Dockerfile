FROM nginx:1.27-alpine

# 기본 nginx 설정: 80 포트에서 /usr/share/nginx/html 서빙 → 그대로 사용
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80

# [핵심] daemon off → nginx가 포그라운드로 PID 1 유지 (컨테이너 종료 방지)
CMD ["nginx", "-g", "daemon off;"]
