"use client";

import { Fragment, type ReactNode } from "react";

/** Escape text for safe HTML-less React text nodes (we build elements, not HTML strings). */
function inlineMarkdown(text: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  // **bold** then *italic* (non-greedy)
  const re = /\*\*(.+?)\*\*|\*(.+?)\*/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) {
      nodes.push(
        <Fragment key={`${keyPrefix}-t${i++}`}>{text.slice(last, m.index)}</Fragment>,
      );
    }
    if (m[1] != null) {
      nodes.push(
        <strong key={`${keyPrefix}-b${i++}`} className="font-semibold">
          {m[1]}
        </strong>,
      );
    } else if (m[2] != null) {
      nodes.push(
        <em key={`${keyPrefix}-i${i++}`} className="italic">
          {m[2]}
        </em>,
      );
    }
    last = m.index + m[0].length;
  }
  if (last < text.length) {
    nodes.push(<Fragment key={`${keyPrefix}-t${i++}`}>{text.slice(last)}</Fragment>);
  }
  return nodes.length ? nodes : [<Fragment key={`${keyPrefix}-empty`}>{text}</Fragment>];
}

/**
 * Light Markdown for assistant bubbles: **bold**, *italic*, line breaks, - / • lists.
 * No HTML injection — React elements only.
 */
export function AssistantMarkdown({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let listItems: string[] = [];
  let bi = 0;

  function flushList() {
    if (!listItems.length) return;
    blocks.push(
      <ul key={`ul-${bi++}`} className="my-1 list-disc space-y-0.5 ps-4">
        {listItems.map((item, idx) => (
          <li key={idx}>{inlineMarkdown(item, `li-${bi}-${idx}`)}</li>
        ))}
      </ul>,
    );
    listItems = [];
  }

  for (let li = 0; li < lines.length; li++) {
    const raw = lines[li];
    const bullet = raw.match(/^\s*[-*•]\s+(.*)$/);
    if (bullet) {
      listItems.push(bullet[1]);
      continue;
    }
    flushList();
    if (raw.trim() === "") {
      blocks.push(<div key={`sp-${bi++}`} className="h-2" />);
      continue;
    }
    blocks.push(
      <p key={`p-${bi++}`} className="mb-1 last:mb-0">
        {inlineMarkdown(raw, `p-${bi}`)}
      </p>,
    );
  }
  flushList();

  return <div className="leading-relaxed">{blocks}</div>;
}
