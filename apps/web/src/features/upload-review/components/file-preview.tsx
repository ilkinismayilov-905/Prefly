"use client";

import { useEffect, useState } from "react";
import { reviewText as t } from "../texts-review";

/**
 * Local preview of a file the person just chose — only images, and only for CLEAN files (the
 * caller never renders this for anything else). Nothing is fetched; the file is read in the browser.
 */
export function FilePreview({ file, name }: { file?: File; name: string }) {
  const [read, setRead] = useState<{ file: File; url: string }>();
  useEffect(() => {
    if (!file?.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = () => setRead({ file, url: String(reader.result) });
    reader.readAsDataURL(file);
    return () => reader.abort();
  }, [file]);
  return read && read.file === file ? (
    // eslint-disable-next-line @next/next/no-img-element -- a local data URL, not an optimisable asset
    <img
      src={read.url}
      alt={t.preview(name)}
      className="border-border mt-2 max-h-40 rounded border"
    />
  ) : (
    <p className="text-text-3 mt-2 text-xs">{t.noPreview}</p>
  );
}
