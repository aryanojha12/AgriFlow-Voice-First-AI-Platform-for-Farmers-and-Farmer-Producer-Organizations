# Builds one React app and serves it with nginx. APP is farmer-app or manager-app.
FROM node:22-slim AS build
ARG APP
WORKDIR /src/app
COPY ${APP}/package.json ${APP}/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ${APP}/ ./
# both vite configs import from ../shared
COPY shared/ ../shared/
RUN npm run build

FROM nginx:alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/app/dist /usr/share/nginx/html
