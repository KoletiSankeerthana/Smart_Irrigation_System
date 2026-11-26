'use client';

import React from 'react';

interface MarkdownRendererProps {
  content: string;
  isUser?: boolean;
}

/**
 * Robust, zero-dependency Markdown renderer tailored for KrishiJal AI agronomic responses.
 * Renders headings, bold highlights, bullet lists, numbered steps, tables, and code snippets
 * with clean Tailwind styling without displaying literal Markdown symbols.
 */
export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, isUser = false }) => {
  if (isUser) {
    return <div className="whitespace-pre-wrap leading-relaxed">{content}</div>;
  }

  // Pre-process text into structured blocks
  const blocks = parseMarkdownBlocks(content);

  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-slate-800 font-normal">
      {blocks.map((block, idx) => {
        switch (block.type) {
          case 'h1':
            return (
              <h1 key={idx} className="text-lg sm:text-xl font-black text-slate-950 mt-4 mb-2 pb-1 border-b border-emerald-900/10">
                {renderInlineFormatting(block.content)}
              </h1>
            );
          case 'h2':
            return (
              <h2 key={idx} className="text-base sm:text-lg font-bold text-slate-900 mt-3.5 mb-1.5 pb-1 border-b border-slate-200/80">
                {renderInlineFormatting(block.content)}
              </h2>
            );
          case 'h3':
            return (
              <h3 key={idx} className="text-sm sm:text-base font-bold text-emerald-950 mt-3 mb-1 flex items-center gap-1.5 border-b border-emerald-100/70 pb-1">
                <span className="h-2 w-2 rounded-full bg-emerald-600 inline-block shrink-0" />
                {renderInlineFormatting(block.content)}
              </h3>
            );
          case 'h4':
            return (
              <h4 key={idx} className="text-xs sm:text-sm font-bold text-slate-900 mt-2 mb-1">
                {renderInlineFormatting(block.content)}
              </h4>
            );
          case 'table':
            return <div key={idx} className="my-3 overflow-x-auto">{renderTable(block.content)}</div>;
          case 'ul':
            return (
              <ul key={idx} className="space-y-1.5 my-2 ml-0.5">
                {block.items?.map((item, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs sm:text-sm text-slate-800">
                    <span className="text-emerald-600 font-bold leading-5 shrink-0 select-none">•</span>
                    <span className="leading-normal">{renderInlineFormatting(item)}</span>
                  </li>
                ))}
              </ul>
            );
          case 'ol':
            return (
              <ol key={idx} className="space-y-2 my-2.5 ml-0.5">
                {block.items?.map((item, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs sm:text-sm text-slate-800">
                    <span className="h-4.5 w-4.5 rounded-full bg-emerald-100 text-emerald-900 font-bold text-[10px] flex items-center justify-center shrink-0 mt-0.5 shadow-2xs">
                      {i + 1}
                    </span>
                    <span className="leading-normal">{renderInlineFormatting(item)}</span>
                  </li>
                ))}
              </ol>
            );
          case 'blockquote':
            return (
              <blockquote key={idx} className="border-l-3 border-emerald-600 bg-emerald-50/50 pl-3 py-1 my-2 text-xs sm:text-sm text-emerald-950 italic rounded-r-lg">
                {renderInlineFormatting(block.content)}
              </blockquote>
            );
          case 'p':
          default:
            return (
              <div key={idx} className="text-xs sm:text-sm text-slate-800 leading-relaxed space-y-1 my-1">
                {block.content.split('\n').map((line, lIdx) => (
                  <div key={lIdx}>{renderInlineFormatting(line)}</div>
                ))}
              </div>
            );
        }
      })}
    </div>
  );
};

interface Block {
  type: 'h1' | 'h2' | 'h3' | 'h4' | 'p' | 'ul' | 'ol' | 'table' | 'blockquote';
  content: string;
  items?: string[];
}

function parseMarkdownBlocks(text: string): Block[] {
  const lines = text.split('\n');
  const blocks: Block[] = [];
  let i = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const line = rawLine.trim();

    if (!line) {
      i++;
      continue;
    }

    // Headings
    if (line.startsWith('#### ')) {
      blocks.push({ type: 'h4', content: line.slice(5).trim() });
      i++;
      continue;
    }
    if (line.startsWith('### ')) {
      blocks.push({ type: 'h3', content: line.slice(4).trim() });
      i++;
      continue;
    }
    if (line.startsWith('## ')) {
      blocks.push({ type: 'h2', content: line.slice(3).trim() });
      i++;
      continue;
    }
    if (line.startsWith('# ')) {
      blocks.push({ type: 'h1', content: line.slice(2).trim() });
      i++;
      continue;
    }

    // Blockquote
    if (line.startsWith('> ')) {
      blocks.push({ type: 'blockquote', content: line.slice(2).trim() });
      i++;
      continue;
    }

    // Markdown Table (begins with |)
    if (line.startsWith('|') && line.endsWith('|')) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('|') && lines[i].trim().endsWith('|')) {
        tableLines.push(lines[i].trim());
        i++;
      }
      blocks.push({ type: 'table', content: tableLines.join('\n') });
      continue;
    }

    // Unordered List (- or *)
    if (/^[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''));
        i++;
      }
      blocks.push({ type: 'ul', content: '', items });
      continue;
    }

    // Numbered List (1. 2. etc.)
    if (/^\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i++;
      }
      blocks.push({ type: 'ol', content: '', items });
      continue;
    }

    // Paragraph (accumulate consecutive non-empty regular lines)
    const pLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('#') &&
      !lines[i].trim().startsWith('>') &&
      !lines[i].trim().startsWith('|') &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      pLines.push(lines[i].trim());
      i++;
    }
    blocks.push({ type: 'p', content: pLines.join('\n') });
  }

  return blocks;
}

function renderTable(tableContent: string) {
  const lines = tableContent.split('\n').filter((l) => l.includes('|'));
  if (lines.length < 2) return null;

  const headerCols = lines[0]
    .split('|')
    .slice(1, -1)
    .map((c) => c.trim());

  // skip divider row if present (e.g. |---|---|)
  let rowStartIndex = 1;
  if (lines.length > 1 && lines[1].replace(/[:\s|-]/g, '') === '') {
    rowStartIndex = 2;
  }

  const rows = lines.slice(rowStartIndex).map((l) =>
    l
      .split('|')
      .slice(1, -1)
      .map((c) => c.trim())
  );

  return (
    <div className="rounded-xl border border-slate-200 overflow-hidden shadow-2xs">
      <table className="w-full text-xs text-left">
        <thead className="bg-emerald-50/90 text-emerald-950 font-bold border-b border-slate-200">
          <tr>
            {headerCols.map((col, idx) => (
              <th key={idx} className="py-2 px-3 tracking-wider">
                {renderInlineFormatting(col)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {rows.map((row, rIdx) => (
            <tr key={rIdx} className="hover:bg-slate-50/80 transition-colors">
              {row.map((cell, cIdx) => (
                <td key={cIdx} className="py-2 px-3 text-slate-800">
                  {renderInlineFormatting(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function renderInlineFormatting(text: string): React.ReactNode[] {
  // Regex tokenizes: bold (**text**), inline code (`code`), and italics (*text*)
  const tokens = text.split(/(\*\*.*?\*\*|`.*?`|\*.*?\*)/g);

  return tokens.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      const boldText = part.slice(2, -2);
      return (
        <strong key={index} className="font-bold text-slate-950">
          {boldText}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      const codeText = part.slice(1, -1);
      return (
        <code key={index} className="px-1.5 py-0.5 rounded bg-slate-200/70 text-emerald-900 font-mono text-[11px] font-semibold">
          {codeText}
        </code>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length >= 2) {
      const italicText = part.slice(1, -1);
      return (
        <em key={index} className="italic text-slate-700">
          {italicText}
        </em>
      );
    }
    return <span key={index}>{part}</span>;
  });
}
