# syntax=docker/dockerfile:1

# ─────────────────────────────────────────────────────────────
# NeuroCity frontend (Next.js 14, standalone output)
# ─────────────────────────────────────────────────────────────
FROM node:20-alpine AS deps
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci


FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build


FROM node:20-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

RUN addgroup -g 10001 nodegrp && adduser -D -u 10001 -G nodegrp nextjs

# Requires `output: "standalone"` in next.config.mjs.
COPY --from=builder --chown=nextjs:nodegrp /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodegrp /app/.next/static ./.next/static
COPY --from=builder --chown=nextjs:nodegrp /app/public ./public

USER nextjs
EXPOSE 3000
CMD ["node", "server.js"]
