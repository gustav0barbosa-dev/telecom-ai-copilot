import type { ReactNode } from "react";

/** Mostra **negrito**, listas e citações [1]. Não interpreta HTML vindo do modelo. */
export function Answer({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  const inline = (line: string): ReactNode[] =>
    line.split(/(\*\*[^*]+\*\*|\[\d+\])/).map((part, i) => {
      if (part.startsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
      const cite = /^\[(\d+)\]$/.exec(part);
      if (!cite) return part;
      return (
        <button
          key={i}
          className="cite"
          aria-label={`Ver fonte ${cite[1]}`}
          onClick={() => onCite(Number(cite[1]))}
        >
          {cite[1]}
        </button>
      );
    });

  return (
    <div className="answer">
      {text.split("\n").map((line, i) => {
        const item = /^\s*(\d+[.)]|[-*•])\s+(.*)/.exec(line);
        if (item) {
          return (
            <div className="step" key={i}>
              <span>{/\d/.test(item[1]) ? item[1].replace(")", ".") : "•"}</span>
              <div>{inline(item[2])}</div>
            </div>
          );
        }
        return line.trim() ? <p key={i}>{inline(line)}</p> : null;
      })}
    </div>
  );
}
