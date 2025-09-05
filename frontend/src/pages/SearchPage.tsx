import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { Search, User, FileText, ArrowRight, Sparkles, Filter, SortAsc } from "lucide-react";
import { useSearchPatientsQuery } from "../store/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Badge } from "../components/ui/badge";
import UnifiedHeader from "../components/UnifiedHeader";

export default function SearchPage() {
  const [q, setQ] = useState("");
  const [sortBy, setSortBy] = useState<'name' | 'count'>('name');
  const navigate = useNavigate();

  const { data, isLoading, refetch } = useSearchPatientsQuery({ q: q || undefined });

  const sortedPatients = data?.patients ? [...data.patients].sort((a, b) => {
    if (sortBy === 'name') {
      return a.label.localeCompare(b.label);
    }
    return b.count - a.count;
  }) : [];

  const handleSearch = () => {
    refetch();
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSearch();
    }
  };

  return (
    <div className="h-screen flex flex-col bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-800 overflow-hidden">
      {/* Unified Header */}
      <UnifiedHeader title="Patientensuche" />
      
      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-6">
        <div className="max-w-6xl mx-auto space-y-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        className="text-center space-y-4"
      >
        <div className="flex items-center justify-center space-x-3">
          <div className="p-3 rounded-full gradient-medical">
            <Search className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-4xl font-bold bg-gradient-to-r from-blue-600 to-blue-800 bg-clip-text text-transparent">
            Patientensuche
          </h1>
        </div>
        <p className="text-slate-600 dark:text-slate-400 text-lg max-w-2xl mx-auto">
          Finden Sie schnell Patienten und greifen Sie sicher auf ihre medizinischen Dokumente zu
        </p>
      </motion.div>

      {/* Search Section */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.2 }}
      >
        <Card className="glass border-slate-200/50 dark:border-slate-700/50 shadow-xl">
          <CardHeader>
            <CardTitle className="flex items-center space-x-2">
              <Search className="w-5 h-5" />
              <span>Erweiterte Suche</span>
            </CardTitle>
            <CardDescription>
              Suchen Sie nach Name, Patienten-ID oder anderen Kriterien
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex space-x-4">
              <div className="flex-1 relative">
                <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <Input
                  placeholder="Patientenname, ID oder andere Kriterien..."
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  onKeyPress={handleKeyPress}
                  className="pl-10 h-12 text-lg"
                />
              </div>
              <Button
                onClick={handleSearch}
                disabled={isLoading}
                className="h-12 px-8 gradient-medical hover:opacity-90"
              >
                {isLoading ? (
                  <div className="flex items-center space-x-2">
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    <span>Suche...</span>
                  </div>
                ) : (
                  <div className="flex items-center space-x-2">
                    <Sparkles className="w-4 h-4" />
                    <span>Suchen</span>
                  </div>
                )}
              </Button>
            </div>
            
            {/* Filters */}
            <div className="flex items-center space-x-4">
              <div className="flex items-center space-x-2">
                <Filter className="w-4 h-4 text-slate-500" />
                <span className="text-sm text-slate-600 dark:text-slate-400">Sortieren nach:</span>
              </div>
              <div className="flex space-x-2">
                <Button
                  variant={sortBy === 'name' ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => setSortBy('name')}
                  className={sortBy === 'name' ? 'gradient-medical' : ''}
                >
                  <SortAsc className="w-3 h-3 mr-1" />
                  Name
                </Button>
                <Button
                  variant={sortBy === 'count' ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => setSortBy('count')}
                  className={sortBy === 'count' ? 'gradient-medical' : ''}
                >
                  <FileText className="w-3 h-3 mr-1" />
                  Dokumente
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      </motion.div>

      {/* Results */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.6, delay: 0.4 }}
        className="space-y-4"
      >
        {isLoading && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[...Array(6)].map((_, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.1 }}
                className="h-32 bg-slate-200 dark:bg-slate-700 rounded-lg animate-pulse"
              />
            ))}
          </div>
        )}

        <AnimatePresence>
          {!isLoading && sortedPatients && sortedPatients.length > 0 && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"
            >
              {sortedPatients.map((patient, index) => (
                <motion.div
                  key={patient.patient_id}
                  initial={{ opacity: 0, y: 20, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -20, scale: 0.95 }}
                  transition={{ 
                    duration: 0.4, 
                    delay: index * 0.1,
                    type: "spring",
                    stiffness: 100
                  }}
                  whileHover={{ 
                    y: -5, 
                    scale: 1.02,
                    transition: { duration: 0.2 }
                  }}
                  whileTap={{ scale: 0.98 }}
                >
                  <Card className="h-full cursor-pointer hover:shadow-xl transition-all duration-300 border-slate-200/50 dark:border-slate-700/50 group">
                    <CardHeader className="pb-3">
                      <div className="flex items-start justify-between">
                        <div className="flex items-center space-x-3">
                          <div className="p-2 rounded-full bg-gradient-to-br from-blue-500 to-purple-600 group-hover:scale-110 transition-transform duration-300">
                            <User className="w-5 h-5 text-white" />
                          </div>
                          <div>
                            <CardTitle className="text-lg group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors">
                              {patient.label}
                            </CardTitle>
                            <CardDescription className="text-sm">
                              ID: {patient.patient_id}
                            </CardDescription>
                          </div>
                        </div>
                        <Badge variant="secondary" className="bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300">
                          {patient.count} Dok.
                        </Badge>
                      </div>
                    </CardHeader>
                    <CardContent className="pt-0">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2 text-sm text-slate-600 dark:text-slate-400">
                          <FileText className="w-4 h-4" />
                          <span>{patient.count} Dokument{patient.count > 1 ? 'e' : ''}</span>
                        </div>
                        <Button
                          onClick={() => navigate(`/arbeitsbereich/mock/${patient.patient_id}`)}
                          className="group-hover:bg-gradient-to-r group-hover:from-blue-500 group-hover:to-blue-600 group-hover:text-white transition-all duration-300"
                          size="sm"
                        >
                          <span>Öffnen</span>
                          <ArrowRight className="w-3 h-3 ml-1 group-hover:translate-x-1 transition-transform" />
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              ))}
            </motion.div>
          )}
        </AnimatePresence>

        {!isLoading && (!sortedPatients || sortedPatients.length === 0) && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5 }}
            className="text-center py-12"
          >
            <div className="p-6 rounded-full bg-slate-100 dark:bg-slate-800 w-24 h-24 mx-auto mb-4 flex items-center justify-center">
              <Search className="w-12 h-12 text-slate-400" />
            </div>
            <h3 className="text-xl font-semibold text-slate-900 dark:text-white mb-2">
              Keine Ergebnisse gefunden
            </h3>
            <p className="text-slate-600 dark:text-slate-400 max-w-md mx-auto">
              Versuchen Sie, Ihre Suchkriterien zu ändern oder verwenden Sie allgemeinere Begriffe.
            </p>
          </motion.div>
        )}
      </motion.div>
        </div>
      </main>
    </div>
  );
}

