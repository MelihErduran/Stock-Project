# syntax=docker/dockerfile:1
FROM node:20-alpine AS deps
WORKDIR /app
COPY apps/web/package.json apps/web/package-lock.json* ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY apps/web .
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ARG NEXT_PUBLIC_PAYMENT_LINK=
ARG NEXT_PUBLIC_PAYMENT_LINK_PERSONAL=
ARG NEXT_PUBLIC_PAYMENT_LINK_INVESTOR=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_PUBLIC_PAYMENT_LINK=$NEXT_PUBLIC_PAYMENT_LINK \
    NEXT_PUBLIC_PAYMENT_LINK_PERSONAL=$NEXT_PUBLIC_PAYMENT_LINK_PERSONAL \
    NEXT_PUBLIC_PAYMENT_LINK_INVESTOR=$NEXT_PUBLIC_PAYMENT_LINK_INVESTOR \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
EXPOSE 3000
CMD ["node", "server.js"]
