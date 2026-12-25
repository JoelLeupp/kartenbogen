/** Screen with all cards, grouped by label. */

import { useEffect, useRef, useState } from "preact/hooks";
import type { Card } from "../core/models";
import { formatSizeCm } from "../core/units";
import { host } from "../host";
import { turnCard } from "../service";
import { download } from "./output";
import { onBack, useApp } from "./state";
import * as text from "./texts";
import { T } from "./texts";
import { BottomSheet, Empty, Icon, IconButton } from "./widgets";

/** All cards are drawn in the same scale, so sizes can be compared. */
const PX_PER_MM = 1.15;

export function AddScans({ strong = false }: { strong?: boolean }) {
  const app = useApp();
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button
        type="button"
        class={strong ? "button main" : "button on-dark"}
        onClick={() => input.current!.click()}
      >
        <Icon name="plus" />
        {T.addScans}
      </button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept="application/pdf,image/jpeg,image/png,image/webp"
        onChange={(event) => {
          const files = [...(event.currentTarget.files ?? [])];
          event.currentTarget.value = "";
          void app.addScans(files.map((file) => ({ name: file.name, read: () => file.arrayBuffer() })));
        }}
      />
    </>
  );
}

/** Small picture of a card. Changes when the card gets a new picture. */
export function useThumbnail(card: Card): string | undefined {
  const { library } = useApp();
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    let current = true;
    const known = pictureVersions.get(card.id) ?? 0;
    library.files.url(library.thumbnailPath(card), `${known}`).then(
      (found) => current && setUrl(found),
      () => {}, // a library copied from the computer may lack the small pictures
    );
    return () => void (current = false);
  }, [card.id, card.size_mm, pictureVersions.get(card.id)]);
  return url;
}

const pictureVersions = new Map<string, number>();
export const pictureChanged = (id: string) => pictureVersions.set(id, Date.now());

export function CardsScreen() {
  const app = useApp();
  const { library, filter, selection } = app;
  const [details, setDetails] = useState<string>();
  const [labelling, setLabelling] = useState(false);
  const all = library.cardsSorted();
  const labels = library.data.labels;
  const chosen = app.chosenCards();

  useEffect(
    () =>
      chosen.length
        ? onBack(() => {
            selection.clear();
            app.refresh();
          })
        : undefined,
    [chosen.length > 0],
  );

  const groups: [string | null, Card[]][] = [
    ...labels.map((label): [string, Card[]] => [label, all.filter((c) => c.labels.includes(label))]),
    [null, all.filter((card) => !card.labels.length)],
  ];
  const visible = groups.filter(([label, cards]) =>
    filter === undefined ? cards.length : label === filter,
  );
  const detailCard = details ? library.cards.get(details) : undefined;

  return (
    <>
      <header class="top">
        <h1>{T.appName}</h1>
        <AddScans />
      </header>
      {all.length > 0 && (
        <div class="filters">
          {[[undefined, T.all, all.length] as const, ...groups.map(([label, cards]) => [label, label ?? T.withoutLabel, cards.length] as const)].map(
            ([label, name, count]) => (
              <button
                type="button"
                key={label ?? name}
                aria-pressed={label === filter}
                onClick={() => app.set({ filter: label })}
              >
                {name} <small>{count}</small>
              </button>
            ),
          )}
        </div>
      )}
      <main class={chosen.length ? "with-panel" : ""}>
        {!all.length && (
          <Empty title={T.noCardsTitle} text={T.noCards}>
            <AddScans strong />
          </Empty>
        )}
        {visible.map(([label, cards]) => {
          const complete = cards.length > 0 && cards.every((card) => selection.has(card.id));
          return (
            <section key={label ?? ""} class="group">
              <div class="row">
                <h2>{label ?? T.withoutLabel}</h2>
                {label !== null && filter === label && (
                  <IconButton icon="more" label={T.editLabel} onClick={() => editLabel(label)} />
                )}
                {cards.length > 0 && (
                  <button
                    type="button"
                    class="link"
                    onClick={() => {
                      for (const { id } of cards) {
                        if (complete) selection.delete(id);
                        else if (!selection.has(id)) selection.set(id, 1);
                      }
                      app.refresh();
                    }}
                  >
                    {complete ? T.selectNone : T.selectAll}
                  </button>
                )}
              </div>
              {!cards.length && <p>{T.noCardsWithLabel}</p>}
              <div class="grid">
                {cards.map((card) => (
                  <CardTile
                    key={card.id}
                    card={card}
                    selected={selection.has(card.id)}
                    onTap={() => app.toggle(card)}
                    onDetails={() => setDetails(card.id)}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </main>
      {chosen.length > 0 && (
        <div class="panel">
          <div class="row">
            <strong>{text.selected(chosen.length)}</strong>
            <IconButton
              icon="close"
              label={T.clearSelection}
              onClick={() => {
                selection.clear();
                app.refresh();
              }}
            />
          </div>
          <div class="row">
            <IconButton icon="label" label={T.labels} onClick={() => setLabelling(true)} />
            <IconButton icon="left" label={T.turnLeft} onClick={() => turn(chosen, 3)} />
            <IconButton icon="right" label={T.turnRight} onClick={() => turn(chosen, 1)} />
            <IconButton icon="trash" label={T.delete} onClick={() => remove(chosen)} />
            <button type="button" class="button main" onClick={() => app.set({ tab: "sheet" })}>
              {T.onSheet}
            </button>
          </div>
        </div>
      )}
      {labelling && chosen.length > 0 && (
        <LabelSheet cards={chosen} onClose={() => setLabelling(false)} />
      )}
      {detailCard && (
        <DetailSheet
          card={detailCard}
          onClose={() => setDetails(undefined)}
          onTurn={(turns) => turn([detailCard], turns)}
          onDelete={() => remove([detailCard])}
        />
      )}
    </>
  );

  async function turn(cards: Card[], quarterTurns: number) {
    await app.run(T.turning, async () => {
      for (const card of cards) {
        await turnCard(library, card, quarterTurns);
        pictureChanged(card.id);
      }
    });
  }

  function remove(cards: Card[]) {
    app.set({
      dialog: {
        message: text.deleteCards(cards.length),
        confirm: T.delete,
        danger: true,
        onConfirm: () => void app.deleteCards(cards),
      },
    });
  }

  function editLabel(label: string) {
    app.set({
      dialog: {
        title: T.editLabel,
        input: { value: label },
        confirm: T.save,
        onConfirm: (value) =>
          void app.run(undefined, async () => {
            if (value.trim()) return app.set({ filter: await library.renameLabel(label, value) });
            const count = all.filter((card) => card.labels.includes(label)).length;
            app.set({
              dialog: {
                message: text.deleteLabel(label, count),
                confirm: T.delete,
                danger: true,
                onConfirm: () =>
                  void app.run(undefined, async () => {
                    await library.deleteLabel(label);
                    app.set({ filter: undefined });
                  }),
              },
            });
          }),
      },
    });
  }
}

function CardTile(props: {
  card: Card;
  selected: boolean;
  onTap: () => void;
  onDetails: () => void;
}) {
  const { card, selected, onTap, onDetails } = props;
  const url = useThumbnail(card);
  const timer = useRef(0);
  const held = useRef(false);
  const stop = () => clearTimeout(timer.current);
  const [width, height] = card.size_mm.map((side) => side * PX_PER_MM);
  return (
    <div class="tile" style={{ width: `${width}px` }}>
      <button
        type="button"
        class="card"
        aria-pressed={selected}
        aria-label={card.title}
        onPointerDown={() => {
          held.current = false;
          timer.current = window.setTimeout(() => {
            held.current = true;
            onDetails();
          }, 450);
        }}
        onPointerUp={stop}
        onPointerCancel={stop}
        onPointerLeave={stop}
        onContextMenu={(event) => event.preventDefault()}
        onClick={() => !held.current && onTap()}
      >
        <img src={url} alt="" loading="lazy" draggable={false} style={{ aspectRatio: `${width}/${height}` }} />
        {selected && (
          <span class="tick">
            <Icon name="check" />
          </span>
        )}
      </button>
      <button type="button" class="tile-name" onClick={onDetails} aria-label={`${card.title}: ${T.details}`}>
        <span>{card.title}</span>
        <Icon name="more" />
      </button>
    </div>
  );
}

function LabelPicker({ cards }: { cards: Card[] }) {
  const app = useApp();
  const { library } = app;
  const set = (label: string, present: boolean) =>
    void app.run(undefined, () => library.setLabel(cards, label, present));
  return (
    <div class="chips">
      {library.data.labels.map((label) => {
        const count = cards.filter((card) => card.labels.includes(label)).length;
        const state = count === cards.length ? "true" : count ? "mixed" : "false";
        return (
          <button type="button" key={label} aria-pressed={state} onClick={() => set(label, state !== "true")}>
            {state === "true" && <Icon name="check" />}
            {state === "mixed" && <Icon name="minus" />}
            {label}
          </button>
        );
      })}
      <button
        type="button"
        class="new"
        onClick={() =>
          app.set({
            dialog: {
              title: T.newLabelTitle,
              input: { value: "", hint: T.newLabelHint },
              confirm: T.save,
              onConfirm: (value) =>
                void app.run(undefined, async () => {
                  const label = await library.addLabel(value);
                  if (label) await library.setLabel(cards, label, true);
                }),
            },
          })
        }
      >
        {T.newLabel}
      </button>
    </div>
  );
}

function LabelSheet({ cards, onClose }: { cards: Card[]; onClose: () => void }) {
  useEffect(() => onBack(onClose), []);
  return (
    <BottomSheet title={`${T.labels}: ${text.cards(cards.length)}`} onClose={onClose}>
      <LabelPicker cards={cards} />
    </BottomSheet>
  );
}

function DetailSheet(props: {
  card: Card;
  onClose: () => void;
  onTurn: (quarterTurns: number) => void;
  onDelete: () => void;
}) {
  const { card, onClose, onTurn, onDelete } = props;
  const app = useApp();
  const { library } = app;
  const url = useThumbnail(card);
  const [title, setTitle] = useState(card.title);
  useEffect(() => onBack(onClose), []);
  const rename = () => {
    const name = title.trim();
    if (!name) setTitle(card.title);
    else if (name !== card.title) void app.run(undefined, () => library.updateCard(card, { title: name }));
  };
  return (
    <BottomSheet title={card.title} onClose={onClose}>
      <img class="detail-picture" src={url} alt="" />
      <p class="hint">
        {formatSizeCm(...card.size_mm)}
        {card.dpi < 290 && `. ${text.lowResolution(card.dpi)}`}
      </p>
      <input
        aria-label={T.cardName}
        value={title}
        maxLength={80}
        onInput={(event) => setTitle(event.currentTarget.value)}
        onBlur={rename}
        onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
      />
      <LabelPicker cards={[card]} />
      <div class="actions">
        <button type="button" class="button" onClick={() => onTurn(3)}>
          <Icon name="left" />
          {T.turnLeft}
        </button>
        <button type="button" class="button" onClick={() => onTurn(1)}>
          <Icon name="right" />
          {T.turnRight}
        </button>
        {library.scans.has(card.source?.scan_id ?? "") && (
          <button type="button" class="button" onClick={() => app.cropAgain(card)}>
            <Icon name="crop" />
            {T.cropAgain}
          </button>
        )}
        <button type="button" class="button" onClick={share}>
          {T.shareCard}
        </button>
        <button type="button" class="button danger-text" onClick={onDelete}>
          <Icon name="trash" />
          {T.delete}
        </button>
      </div>
    </BottomSheet>
  );

  function share() {
    const path = library.imagePath(card);
    void app.run(undefined, async () => {
      if (host) host.share(JSON.stringify([path]));
      else download(await library.files.read(path), card.image);
    });
  }
}
