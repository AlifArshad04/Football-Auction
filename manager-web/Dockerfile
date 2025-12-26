FROM node:18-slim AS build
WORKDIR /app
COPY manager-web/package*.json ./
RUN npm install --prefer-offline
COPY manager-web /app
RUN npm run build

FROM node:18-slim
WORKDIR /app
COPY --from=build /app/dist ./dist
RUN npm install -g serve
EXPOSE 3002
CMD ["serve", "-s", "dist", "-l", "3002", "-n"]
