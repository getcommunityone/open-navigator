import { Link } from "react-router-dom";
import { STATE_CODE_TO_NAME } from "../../utils/stateMapping";
import { track } from "../../lib/analytics";
import TakeAction from "../actions/TakeAction";

/**
 * Where the map is (#2304): "United States › Alabama", the country a step back up, and, when the map shows a place the
 * story doesn't speak for, the one way into that place's story, as a plain link. Clicking the map itself never opens it.
 */
export default function MapDrillBar({
  stateCode,
  onCountry,
  storyHref,
  linkWords,
  topic,
  subject,
}: {
  stateCode: string;
  onCountry: () => void;
  storyHref: string | null;
  /** Default "Read <state>'s story". */ linkWords?: string;
  /** With `subject`: the drilled state's next meeting and actions (#2305). */ topic?: string;
  subject?: string;
}) {
  const name = STATE_CODE_TO_NAME[stateCode] ?? stateCode;
  return (
    <>
      <nav
        aria-label="Where the map is"
        className="map-drill-bar"
        data-map-drill={stateCode}
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "baseline",
          gap: "0.4em 0.9em",
          margin: "0 0 0.5rem",
          fontSize: "0.9rem",
        }}
      >
        <span>
          <button type="button" className="folio-link-btn" onClick={onCountry}>
            United States
          </button>
          <span aria-hidden="true"> › </span>
          <strong aria-current="location">{name}</strong>
        </span>
        {storyHref && (
          <Link
            to={storyHref}
            className="font-semibold text-teal-800 underline"
            data-map-story-link=""
            onClick={() =>
              track("select_content", {
                content_type: "story_from_map",
                item_id: stateCode,
              })
            }
          >
            {linkWords ?? `Read ${name}’s story`}{" "}
            <span aria-hidden="true">→</span>
          </Link>
        )}
      </nav>
      {topic && subject && (
        <TakeAction topic={topic} stateCode={stateCode} subject={subject} />
      )}
    </>
  );
}
