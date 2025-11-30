# 1. Use the official Node.js image
FROM node:18-alpine

# 2. Set working directory
WORKDIR /app

# 3. Copy package.json to install dependencies first
COPY package.json .

# 4. Install the dependencies
RUN npm install

# 5. Copy the rest of the React code
COPY . .

# 6. Expose the React port
EXPOSE 3000

# 7. Start the app
CMD ["npm", "start"]