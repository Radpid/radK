import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Send, 
  Bot, 
  User, 
  Sparkles, 
  FileText, 
  Search, 
  Lightbulb,
  MessageSquare,
  Zap,
  Brain,
  Target,
  TrendingUp
} from 'lucide-react';
import { Button } from './ui/button';
import { Card, CardContent } from './ui/card';
import { Badge } from './ui/badge';

interface Message {
  id: string;
  type: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

interface ChatPanelProps {
  source: string;
  patientId: string;
  isActive: boolean;
}

const suggestions = [
  {
    icon: <FileText className="w-4 h-4" />,
    title: "Dokumente zusammenfassen",
    description: "Geben Sie mir eine Zusammenfassung der Patientendokumente",
    prompt: "Können Sie mir eine vollständige Zusammenfassung der medizinischen Dokumente dieses Patienten erstellen?"
  },
  {
    icon: <Search className="w-4 h-4" />,
    title: "Symptome suchen",
    description: "Finden Sie Informationen zu spezifischen Symptomen",
    prompt: "Welche Symptome werden in den Dokumenten erwähnt?"
  },
  {
    icon: <TrendingUp className="w-4 h-4" />,
    title: "Entwicklung analysieren",
    description: "Analysieren Sie die Entwicklung der Patientenbehandlung",
    prompt: "Wie hat sich der Gesundheitszustand des Patienten im Laufe der Zeit entwickelt?"
  },
  {
    icon: <Target className="w-4 h-4" />,
    title: "Hauptdiagnosen",
    description: "Identifizieren Sie die Hauptdiagnosen",
    prompt: "Welche Hauptdiagnosen werden in den Dokumenten erwähnt?"
  }
];

export default function ChatPanel({ source, patientId, isActive }: ChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async (content: string) => {
    if (!content.trim() || !isActive) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      content: content.trim(),
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsTyping(true);

    // Simuler une réponse de l'IA
    setTimeout(() => {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        type: 'assistant',
        content: `Je traite votre demande concernant les documents du patient ${patientId} de la source ${source}. Voici une réponse basée sur l'analyse des documents médicaux...`,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, assistantMessage]);
      setIsTyping(false);
    }, 2000);
  };

  const handleSuggestionClick = (prompt: string) => {
    handleSendMessage(prompt);
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      e.preventDefault();
      handleSendMessage(inputValue);
    }
  };

  return (
    <div className="h-full flex flex-col bg-gradient-to-b from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-800">
      {/* Header */}
      <div className="p-6 border-b border-slate-200/50 dark:border-slate-700/50 bg-white/80 dark:bg-slate-900/80 backdrop-blur-xl">
        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600">
            <Bot className="w-6 h-6 text-white" />
          </div>
          <div>
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
              KI-Assistent
            </h3>
            <div className="flex items-center space-x-2">
              <Badge 
                variant={isActive ? "default" : "secondary"}
                className={isActive ? "bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300" : ""}
              >
                {isActive ? (
                  <>
                    <Sparkles className="w-3 h-3 mr-1" />
                    Aktiv
                  </>
                ) : (
                  <>
                    <Brain className="w-3 h-3 mr-1" />
                    Wartend
                  </>
                )}
              </Badge>
            </div>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.length === 0 && isActive && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            <div className="text-center mb-6">
              <div className="p-4 rounded-full bg-gradient-to-br from-blue-100 to-purple-100 dark:from-blue-900 dark:to-purple-900 w-16 h-16 mx-auto mb-4 flex items-center justify-center">
                <MessageSquare className="w-8 h-8 text-blue-600 dark:text-blue-400" />
              </div>
              <h4 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
                Wie kann ich Ihnen helfen?
              </h4>
              <p className="text-slate-600 dark:text-slate-400 text-sm">
                Stellen Sie Ihre Fragen zu den Dokumenten des Patienten {patientId}
              </p>
            </div>

            {/* Suggestions */}
            <div className="grid gap-3">
              {suggestions.map((suggestion, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.1 }}
                >
                  <Card 
                    className="cursor-pointer hover:shadow-md transition-all duration-200 border-slate-200 dark:border-slate-700 hover:border-blue-300 dark:hover:border-blue-600"
                    onClick={() => handleSuggestionClick(suggestion.prompt)}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-start space-x-3">
                        <div className="p-2 rounded-lg bg-blue-100 dark:bg-blue-900">
                          {suggestion.icon}
                        </div>
                        <div className="flex-1">
                          <h5 className="font-medium text-slate-900 dark:text-white text-sm">
                            {suggestion.title}
                          </h5>
                          <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                            {suggestion.description}
                          </p>
              </div>
                        <Zap className="w-4 h-4 text-slate-400" />
          </div>
                    </CardContent>
                  </Card>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}

        {messages.length === 0 && !isActive && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="text-center py-12"
          >
            <div className="p-6 rounded-full bg-slate-100 dark:bg-slate-800 w-24 h-24 mx-auto mb-6 flex items-center justify-center">
              <Brain className="w-12 h-12 text-slate-400" />
            </div>
            <h4 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
              En attente du traitement
            </h4>
            <p className="text-slate-600 dark:text-slate-400 text-sm max-w-xs mx-auto">
              Les documents sont en cours de traitement. Le chat sera disponible une fois l'analyse terminée.
            </p>
          </motion.div>
        )}

        {/* Messages */}
        <AnimatePresence>
          {messages.map((message) => (
            <motion.div
              key={message.id}
              initial={{ opacity: 0, y: 20, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -20, scale: 0.95 }}
              transition={{ duration: 0.3 }}
              className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div className={`flex items-start space-x-3 max-w-[80%] ${message.type === 'user' ? 'flex-row-reverse space-x-reverse' : ''}`}>
                <div className={`p-2 rounded-lg ${
                  message.type === 'user' 
                    ? 'bg-gradient-to-br from-blue-500 to-purple-600' 
                    : 'bg-slate-100 dark:bg-slate-800'
                }`}>
                  {message.type === 'user' ? (
                    <User className="w-4 h-4 text-white" />
                  ) : (
                    <Bot className="w-4 h-4 text-slate-600 dark:text-slate-400" />
                  )}
                </div>
                <div className={`rounded-2xl px-4 py-3 ${
                  message.type === 'user'
                    ? 'bg-gradient-to-br from-blue-500 to-purple-600 text-white'
                    : 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white border border-slate-200 dark:border-slate-700'
                }`}>
                  <p className="text-sm leading-relaxed">{message.content}</p>
                  <p className={`text-xs mt-2 ${
                    message.type === 'user' 
                      ? 'text-blue-100' 
                      : 'text-slate-500 dark:text-slate-400'
                  }`}>
                    {message.timestamp.toLocaleTimeString()}
                  </p>
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>

        {/* Typing indicator */}
        {isTyping && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex justify-start"
          >
            <div className="flex items-start space-x-3">
              <div className="p-2 rounded-lg bg-slate-100 dark:bg-slate-800">
                <Bot className="w-4 h-4 text-slate-600 dark:text-slate-400" />
              </div>
              <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl px-4 py-3">
                <div className="flex space-x-1">
                  <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce"></div>
                  <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
                  <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                </div>
              </div>
            </div>
          </motion.div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      {isActive && (
        <div className="p-6 border-t border-slate-200/50 dark:border-slate-700/50 bg-white/80 dark:bg-slate-900/80 backdrop-blur-xl">
          <div className="flex space-x-3">
          <div className="flex-1 relative">
              <textarea
                ref={textareaRef}
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={handleKeyPress}
                placeholder="Stellen Sie Ihre Frage zu den Dokumenten..."
                className="w-full min-h-[60px] max-h-[120px] px-3 py-2 pr-12 border border-slate-200 dark:border-slate-700 rounded-md bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 dark:focus:ring-blue-400 focus:border-blue-500 dark:focus:border-blue-400 resize-none"
                disabled={isTyping}
                rows={2}
              />
              <Button
                size="icon"
                className="absolute right-2 bottom-2 h-8 w-8 bg-gradient-to-br from-blue-500 to-purple-600 hover:from-blue-600 hover:to-purple-700"
                onClick={() => handleSendMessage(inputValue)}
                disabled={!inputValue.trim() || isTyping}
              >
                <Send className="w-4 h-4" />
              </Button>
            </div>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-2 text-center">
            Appuyez sur Ctrl+Entrée pour envoyer
          </p>
        </div>
      )}
    </div>
  );
}