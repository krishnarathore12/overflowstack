CREATE TABLE notes (
    id integer GENERATED ALWAYS AS IDENTITY,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_notes PRIMARY KEY (id),
    CONSTRAINT ck_notes_title_not_blank CHECK (title ~ '\S'),
    CONSTRAINT ck_notes_title_max_length CHECK (char_length(title) <= 200)
);
