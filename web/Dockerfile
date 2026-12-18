# Builds the SPA, then serves the static files with nginx.
# Build from the repo root: the app imports data/boundaries/us-bas.geojson.
FROM node:22-slim AS build
WORKDIR /repo/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
COPY data/boundaries/us-bas.geojson /repo/data/boundaries/
RUN npm run build

FROM nginx:1.29-alpine
COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/web/dist /usr/share/nginx/html
