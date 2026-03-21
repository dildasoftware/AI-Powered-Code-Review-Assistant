# Lightweight Alpine-based image with Python and Node.js
FROM python:3.11-alpine

# Install Node.js
RUN apk add --no-cache nodejs npm

# Create a non-root user for security
RUN addgroup -S student && adduser -S student -G student

# Set work directory
WORKDIR /home/student

# Switch to non-root user
USER student

# Standard command (will be overridden)
CMD ["python3", "--version"]
