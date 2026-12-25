/** Frame of the app: start, navigation, dialogs and messages. */

import { useEffect, useReducer, useRef, useState } from "preact/hooks";
import type { HostEvent } from "../host";
import { openFiles } from "../storage/files";
import { Library } from "../storage/library";
import { CardsScreen } from "./cards";
import { CropScreen } from "./crop";
import { SheetScreen } from "./sheet";
import { AppState, type Dialog, onBack, StateContext, type Tab } from "./state";
import * as text from "./texts";
import { T } from "./texts";
import { Icon } from "./widgets";

export function App() {
  const [, refresh] = useReducer((n: number) => n + 1, 0);
  const [app, setApp] = useState<AppState>();
  const [error, setError] = useState("");

  useEffect(() => {
    Library.open(openFiles())
      .then((library) => {
        const state = new AppState(library, () => refresh(undefined as never));
        window.kartenbogenEvent = (event: HostEvent) => {
          if (event.type === "saved") state.say(text.saved(event.name));
          else if (event.type === "failed") state.say(`${T.error}: ${event.message}`);
          else void state.takeShared();
        };
        setApp(state);
        if (library.unreadable) state.say(text.unreadable(library.unreadable));
        void state.takeShared();
      })
      .catch((reason) => setError(String(reason)));
  }, []);

  if (error) {
    return (
      <div class="empty">
        <h2>{T.startError}</h2>
        <p>{error}</p>
      </div>
    );
  }
  if (!app) return null;
  return (
    <StateContext.Provider value={app}>
      <Screen app={app} />
      {app.dialog && <DialogView dialog={app.dialog} onClose={() => app.set({ dialog: undefined })} />}
      {app.toast && (
        <div class="toast" role="status">
          {app.toast}
        </div>
      )}
      {app.busy && (
        <div class="overlay busy" role="alert">
          <div class="spinner" />
          {app.busy}
        </div>
      )}
    </StateContext.Provider>
  );
}

function Screen({ app }: { app: AppState }) {
  const { tab } = app;
  // The back button returns to the cards before it leaves the app.
  useEffect(() => (tab === "cards" ? undefined : onBack(() => app.set({ tab: "cards" }))), [tab]);

  if (tab === "crop" && app.editing) return <CropScreen />;
  const waiting = [...app.library.scans.values()]
    .flatMap((scan) => scan.pages)
    .filter((page) => page.status === "new").length;
  const items: [Tab, string, "cards" | "crop" | "sheet", number][] = [
    ["cards", T.navCards, "cards", 0],
    ["crop", T.navCrop, "crop", waiting],
    ["sheet", T.navSheet, "sheet", app.chosenCards().length],
  ];
  return (
    <>
      {tab === "cards" ? <CardsScreen /> : tab === "crop" ? <CropScreen /> : <SheetScreen />}
      <nav class="tabs">
        {items.map(([id, name, icon, count]) => (
          <button
            type="button"
            key={id}
            aria-current={id === tab ? "page" : undefined}
            onClick={() => app.set({ tab: id })}
          >
            <span class="tab-icon">
              <Icon name={icon} />
              {count > 0 && <span class="badge">{count}</span>}
            </span>
            {name}
          </button>
        ))}
      </nav>
    </>
  );
}

function DialogView({ dialog, onClose }: { dialog: Dialog; onClose: () => void }) {
  const [value, setValue] = useState(dialog.input?.value ?? "");
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => onBack(onClose), []);
  useEffect(() => field.current?.focus(), []);
  return (
    <div class="overlay center" role="dialog" aria-label={dialog.title ?? dialog.message}>
      <form
        class="dialog"
        onSubmit={(event) => {
          event.preventDefault();
          onClose();
          dialog.onConfirm(value);
        }}
      >
        {dialog.title && <h2>{dialog.title}</h2>}
        {dialog.message && <p>{dialog.message}</p>}
        {dialog.input && (
          <input
            ref={field}
            value={value}
            maxLength={80}
            placeholder={dialog.input.hint}
            aria-label={dialog.title}
            onInput={(event) => setValue(event.currentTarget.value)}
          />
        )}
        <div class="row end">
          {dialog.confirm !== T.close && (
            <button type="button" class="button" onClick={onClose}>
              {T.cancel}
            </button>
          )}
          <button type="submit" class={`button ${dialog.danger ? "danger" : "strong"}`}>
            {dialog.confirm}
          </button>
        </div>
      </form>
    </div>
  );
}
