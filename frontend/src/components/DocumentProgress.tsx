import { motion } from 'framer-motion';
import { CheckCircle, Clock, AlertCircle, Loader2 } from 'lucide-react';
import { Badge } from './ui/badge';

interface DocumentProgressProps {
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress?: number;
  taskName?: string;
}

export default function DocumentProgress({ status, progress = 0, taskName }: DocumentProgressProps) {
  const getStatusIcon = () => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'processing':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
      case 'failed':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Clock className="w-4 h-4 text-yellow-500" />;
    }
  };

  const getStatusText = () => {
    switch (status) {
      case 'completed':
        return 'Abgeschlossen';
      case 'processing':
        return 'Verarbeitung...';
      case 'failed':
        return 'Fehlgeschlagen';
      default:
        return 'Wartend';
    }
  };

  const getStatusColor = () => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300';
      case 'processing':
        return 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300';
      case 'failed':
        return 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300';
      default:
        return 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300';
    }
  };

  return (
    <div className="space-y-2">
      {/* Status Badge */}
      <div className="flex items-center space-x-2">
        {getStatusIcon()}
        <Badge className={getStatusColor()}>
          {getStatusText()}
        </Badge>
        {taskName && (
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {taskName}
          </span>
        )}
      </div>

      {/* Progress Bar */}
      {status === 'processing' && (
        <div className="w-full bg-slate-200 dark:bg-slate-700 rounded-full h-2 overflow-hidden">
          <motion.div
            className="h-full bg-gradient-to-r from-blue-500 to-blue-600 rounded-full"
            initial={{ width: 0 }}
            animate={{ width: `${progress}%` }}
            transition={{ duration: 0.5, ease: "easeOut" }}
          />
        </div>
      )}

      {/* Progress Text */}
      {status === 'processing' && (
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="text-xs text-slate-600 dark:text-slate-400"
        >
          {progress}% abgeschlossen
        </motion.p>
      )}
    </div>
  );
}
