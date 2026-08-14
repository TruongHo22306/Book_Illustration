import { ChangeEvent, FormEvent, useState } from "react";

import type { CreateProjectInput } from "../../api/types";

interface ProjectCreateFormProps {
  onCreate: (input: CreateProjectInput) => Promise<void>;
}

type CreateMode = "text" | "file";

export function ProjectCreateForm({ onCreate }: ProjectCreateFormProps) {
  const [title, setTitle] = useState("");
  const [mode, setMode] = useState<CreateMode>("text");
  const [bookText, setBookText] = useState("");
  const [bookFile, setBookFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }

    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setError("Project title is required.");
      return;
    }

    const input = inputForMode(trimmedTitle);
    if (!input) {
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      await onCreate(input);
      setTitle("");
      setBookText("");
      setBookFile(null);
      setMode("text");
    } catch (caughtError) {
      setError(
        caughtError instanceof Error ? caughtError.message : "Could not create project."
      );
    } finally {
      setSubmitting(false);
    }
  }

  function inputForMode(trimmedTitle: string): CreateProjectInput | null {
    if (mode === "text") {
      if (!bookText.trim()) {
        setError("Book text is required.");
        return null;
      }
      return { title: trimmedTitle, mode: "text", bookText };
    }

    if (!bookFile) {
      setError("Choose a .txt file.");
      return null;
    }
    if (!bookFile.name.toLowerCase().endsWith(".txt")) {
      setError("Only .txt files are supported.");
      return null;
    }
    return { title: trimmedTitle, mode: "file", bookFile };
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const nextFile = event.target.files?.[0] ?? null;
    setBookFile(nextFile);
    setError(null);
  }

  return (
    <section className="panel" aria-labelledby="create-project-title">
      <div className="panel-heading">
        <h2 id="create-project-title">Create Project</h2>
      </div>

      <form className="form-stack" onSubmit={handleSubmit} noValidate>
        <label className="field">
          <span>Project title</span>
          <input
            name="title"
            value={title}
            onChange={(event) => {
              setTitle(event.target.value);
              setError(null);
            }}
            required
            disabled={submitting}
          />
        </label>

        <fieldset className="segmented-control">
          <legend>Book source</legend>
          <label>
            <input
              type="radio"
              name="book-source"
              value="text"
              checked={mode === "text"}
              onChange={() => {
                setMode("text");
                setError(null);
              }}
              disabled={submitting}
            />
            <span>Paste text</span>
          </label>
          <label>
            <input
              type="radio"
              name="book-source"
              value="file"
              checked={mode === "file"}
              onChange={() => {
                setMode("file");
                setError(null);
              }}
              disabled={submitting}
            />
            <span>Upload .txt</span>
          </label>
        </fieldset>

        {mode === "text" ? (
          <label className="field">
            <span>Book text</span>
            <textarea
              name="bookText"
              rows={8}
              value={bookText}
              onChange={(event) => {
                setBookText(event.target.value);
                setError(null);
              }}
              required
              disabled={submitting}
            />
          </label>
        ) : (
          <label className="field">
            <span>Book file</span>
            <input
              name="bookFile"
              type="file"
              accept=".txt,text/plain"
              onChange={handleFileChange}
              required
              disabled={submitting}
            />
          </label>
        )}

        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}

        <button className="primary-button" type="submit" disabled={submitting}>
          {submitting ? "Creating..." : "Create project"}
        </button>
      </form>
    </section>
  );
}
