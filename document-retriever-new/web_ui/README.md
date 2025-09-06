# Document Retriever UI

A React TypeScript application with Redux and Material-UI components for interacting with the Document Retriever API backend.

## Features

- **Authentication**: Login with username/password and role selection
- **Chat Interface**: Real-time streaming chat with the document retrieval agent
- **URL Parameters**: Patient ID and source are extracted from URL (`/chat/{patient_id}/{source}`)
- **Material-UI**: Modern, responsive design with MUI components
- **Redux State Management**: Centralized state management for auth and chat
- **TypeScript**: Full type safety throughout the application

## Prerequisites

- Node.js (version 16 or higher)
- npm or yarn
- Document Retriever API backend running

## Installation

1. Navigate to the web_ui directory:
   ```bash
   cd web_ui
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Create environment file:
   ```bash
   cp env.example .env
   ```

4. Update the `.env` file with your API URL:
   ```
   VITE_API_URL=http://localhost:8000
   ```

## Development

Start the development server:
```bash
npm run dev
```

The application will be available at `http://localhost:3000`.

## Usage

### Authentication
1. Navigate to the application
2. Enter your username and password
3. Select your role (User or Admin)
4. Click "Sign In"

### Chat Interface
1. After authentication, navigate to: `/chat/{patient_id}/{source}`
   - Example: `/chat/12345/synedra`
2. The chat interface will load with patient and source information
3. Start chatting with the document retrieval agent
4. The agent will:
   - Plan your request
   - Search and rank relevant documents
   - Generate responses based on the retrieved documents

### URL Structure
- Login: `/login`
- Chat: `/chat/{patient_id}/{source}`
  - `patient_id`: The patient identifier
  - `source`: The document source (e.g., "synedra", "epic", etc.)

## API Integration

The application integrates with the following backend endpoints:

- `POST /auth/login` - User authentication
- `POST /auth/login/{source}` - Source-specific authentication
- `GET /auth/me` - Get current user info
- `POST /chat/start` - Start a chat session
- `POST /chat/stream/{stream_id}` - Stream chat responses
- `POST /chat/cancel/{stream_id}` - Cancel a chat session
- `GET /chat/status/{stream_id}` - Check chat status

## Project Structure

```
src/
├── components/          # React components
│   ├── Login.tsx       # Authentication component
│   ├── ChatInterface.tsx # Main chat interface
│   ├── ChatPage.tsx    # Chat page wrapper
│   └── ProtectedRoute.tsx # Route protection
├── store/              # Redux store and slices
│   ├── index.ts        # Store configuration
│   ├── authSlice.ts    # Authentication state
│   └── chatSlice.ts    # Chat state
├── services/           # API services
│   └── apiService.ts   # Main API service
├── types/              # TypeScript type definitions
│   └── index.ts        # Shared types
├── App.tsx             # Main app component
└── main.tsx            # Application entry point
```

## Building for Production

```bash
npm run build
```

The built files will be in the `dist` directory.

## Environment Variables

- `VITE_API_URL`: The base URL of the Document Retriever API backend

## Dependencies

### Main Dependencies
- React 18
- TypeScript
- Redux Toolkit
- Material-UI (MUI)
- React Router
- Axios
- Microsoft Fetch Event Source

### Development Dependencies
- Vite
- ESLint
- TypeScript ESLint

## Troubleshooting

### Common Issues

1. **CORS Errors**: Ensure your backend API has CORS configured to allow requests from the frontend URL.

2. **Authentication Issues**: Verify that your backend is running and the API URL in `.env` is correct.

3. **Streaming Issues**: Check that the backend supports Server-Sent Events (SSE) for the chat streaming functionality.

### Development Tips

- Use browser developer tools to monitor network requests and Redux state
- Check the console for any error messages
- Verify that the backend API is accessible from your development environment

## Contributing

1. Follow TypeScript best practices
2. Use Material-UI components for consistency
3. Maintain Redux state immutability
4. Add proper error handling
5. Write meaningful commit messages
