export type Mapping = Record<string, string[]>;

export interface Target {
  name: string;
  kind: string;
  isGroup: boolean;
  members: string[];
  submodels: string[];
}

export interface Source {
  name: string;
  layers: number;
  effects: number;
  subRows: string[];
}

export interface Session {
  id: string;
  showDir: string;
  targets: Target[];
  sequence: null | {
    file: string;
    frameMs: number;
    durationS: number;
    media: string;
    timingTracks: string[];
    sources: Source[];
  };
  mapping: Mapping;
  render: {
    state: "idle" | "running" | "done" | "failed";
    error: string;
    ok: boolean | null;
    seconds: number | null;
    fseq: string | null;
    logTail: string;
  };
}

export interface Health {
  version: string;
  xlights: string | null;
}
