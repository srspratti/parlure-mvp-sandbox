import React, { useMemo } from 'react';
import ReactQuill from 'react-quill';
import 'react-quill/dist/quill.snow.css';
import './rich-editor.css';

/**
 * Rich-text editor that outputs HTML.
 * Backed by react-quill (Quill 1.x).
 */
export default function RichEditor({ value, onChange, placeholder, testId }) {
  const modules = useMemo(() => ({
    toolbar: [
      [{ header: [1, 2, 3, false] }],
      ['bold', 'italic', 'underline'],
      [{ list: 'ordered' }, { list: 'bullet' }],
      ['blockquote', 'link'],
      ['clean'],
    ],
    clipboard: { matchVisual: false },
  }), []);
  return (
    <div className="rich-editor" data-testid={testId}>
      <ReactQuill
        theme="snow"
        value={value || ''}
        onChange={onChange}
        placeholder={placeholder}
        modules={modules}
      />
    </div>
  );
}
