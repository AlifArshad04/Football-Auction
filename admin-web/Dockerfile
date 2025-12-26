FROM node:18-slim AS build
WORKDIR /app
COPY admin-web/package*.json ./
RUN npm install --prefer-offline
COPY admin-web /app
RUN npm run build

FROM node:18-slim
WORKDIR /app
COPY --from=build /app/dist ./dist
RUN npm install -g serve
EXPOSE 3001
CMD ["serve", "-s", "dist", "-l", "3001", "-n"]
