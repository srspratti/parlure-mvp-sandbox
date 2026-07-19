import React from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import './rich-editor.css';
import {
  Bold, Italic, List, ListOrdered, Quote, Heading1, Heading2, Link as LinkIcon, Undo2, Redo2,
} from 'lucide-react';

/**
 * Rich-text editor built on TipTap (React 19 compatible).
 * Outputs HTML into `value`; call `onChange(html)` on every keystroke.
 */
export default function RichEditor({ value, onChange, placeholder, testId }) {
  const editor = useEditor({
    extensions: [
      StarterKit.configure({ heading: { levels: [1, 2, 3] } }),
      Link.configure({ openOnClick: false, autolink: true, HTMLAttributes: { rel: 'noopener noreferrer' } }),
    ],
    content: value || '',
    onUpdate: ({ editor }) => {
      onChange?.(editor.getHTML());
    },
    editorProps: {
      attributes: {
        class: 'rich-editor-content',
        'data-placeholder': placeholder || '',
      },
    },
  });

  // Sync external value changes (e.g. loading a lesson) into the editor.
  React.useEffect(() => {
    if (editor && value !== undefined && value !== editor.getHTML()) {
      editor.commands.setContent(value || '', false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, editor]);

  if (!editor) return null;

  const setLink = () => {
    const previous = editor.getAttributes('link').href;
    const url = window.prompt('URL du lien', previous || 'https://');
    if (url === null) return;
    if (url === '') { editor.chain().focus().extendMarkRange('link').unsetLink().run(); return; }
    editor.chain().focus().extendMarkRange('link').setLink({ href: url }).run();
  };

  const Btn = ({ onClick, active, children, label, tid }) => (
    <button
      type="button"
      onClick={onClick}
      title={label}
      aria-label={label}
      data-testid={tid}
      className={`h-8 min-w-8 px-2 rounded-md text-sm inline-flex items-center justify-center border transition-colors ${
        active
          ? 'bg-bordeaux text-white border-bordeaux'
          : 'bg-white text-ink border-[#E2D9D0] hover:bg-bone-2'
      }`}
    >
      {children}
    </button>
  );

  return (
    <div className="rich-editor-tiptap" data-testid={testId}>
      <div className="rich-editor-toolbar" data-testid={`${testId}-toolbar`}>
        <Btn label="Titre 1" onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()} active={editor.isActive('heading', { level: 1 })} tid={`${testId}-h1`}>
          <Heading1 className="h-4 w-4" />
        </Btn>
        <Btn label="Titre 2" onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()} active={editor.isActive('heading', { level: 2 })} tid={`${testId}-h2`}>
          <Heading2 className="h-4 w-4" />
        </Btn>
        <span className="rich-editor-divider" />
        <Btn label="Gras" onClick={() => editor.chain().focus().toggleBold().run()} active={editor.isActive('bold')} tid={`${testId}-bold`}>
          <Bold className="h-4 w-4" />
        </Btn>
        <Btn label="Italique" onClick={() => editor.chain().focus().toggleItalic().run()} active={editor.isActive('italic')} tid={`${testId}-italic`}>
          <Italic className="h-4 w-4" />
        </Btn>
        <span className="rich-editor-divider" />
        <Btn label="Liste à puces" onClick={() => editor.chain().focus().toggleBulletList().run()} active={editor.isActive('bulletList')} tid={`${testId}-ul`}>
          <List className="h-4 w-4" />
        </Btn>
        <Btn label="Liste numérotée" onClick={() => editor.chain().focus().toggleOrderedList().run()} active={editor.isActive('orderedList')} tid={`${testId}-ol`}>
          <ListOrdered className="h-4 w-4" />
        </Btn>
        <Btn label="Citation" onClick={() => editor.chain().focus().toggleBlockquote().run()} active={editor.isActive('blockquote')} tid={`${testId}-quote`}>
          <Quote className="h-4 w-4" />
        </Btn>
        <span className="rich-editor-divider" />
        <Btn label="Lien" onClick={setLink} active={editor.isActive('link')} tid={`${testId}-link`}>
          <LinkIcon className="h-4 w-4" />
        </Btn>
        <span className="rich-editor-divider" />
        <Btn label="Annuler" onClick={() => editor.chain().focus().undo().run()} tid={`${testId}-undo`}>
          <Undo2 className="h-4 w-4" />
        </Btn>
        <Btn label="Rétablir" onClick={() => editor.chain().focus().redo().run()} tid={`${testId}-redo`}>
          <Redo2 className="h-4 w-4" />
        </Btn>
      </div>
      <EditorContent editor={editor} />
    </div>
  );
}
