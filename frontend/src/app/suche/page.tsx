"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useSearchPatientsQuery } from "@/store/api";

export default function SuchePage() {
  const [q, setQ] = useState("");
  const router = useRouter();

  const { data, isLoading, refetch } = useSearchPatientsQuery({ q: q || undefined });

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-semibold mb-4">Patientensuche</h1>
      <div className="join w-full mb-6">
        <input 
          className="input input-bordered join-item w-full" 
          placeholder="Name oder ID" 
          value={q} 
          onChange={(e) => setQ(e.target.value)} 
        />
        <button 
          className={`btn btn-primary join-item ${isLoading ? "loading" : ""}`} 
          onClick={() => refetch()}
        >
          Suchen
        </button>
      </div>
      <ul className="space-y-2">
        {data?.patients.map((p) => (
          <li key={p.patient_id} className="card bg-base-100 border shadow-sm">
            <div className="card-body py-3 px-4 flex-row items-center justify-between">
              <div>
                <div className="font-medium">{p.label}</div>
                <div className="text-sm opacity-70">Dokumente: {p.count}</div>
              </div>
              <button 
                className="btn btn-sm btn-secondary" 
                onClick={() => router.push(`/arbeitsbereich/mock/${p.patient_id}`)}
              >
                Öffnen
              </button>
            </div>
          </li>
        ))}
        {data?.patients.length === 0 && !isLoading && <div className="opacity-60">Keine Ergebnisse</div>}
      </ul>
    </div>
  );
}
