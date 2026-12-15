export default function Sprout() {
  return (
    <svg
      aria-hidden="true"
      className="sprout"
      viewBox="0 0 340 245"
      fill="none"
    >
      <defs>
        <linearGradient id="leaf" x2="0.6" y2="1">
          <stop stopColor="#88d2aa" />
          <stop offset="1" stopColor="#32987c" />
        </linearGradient>
        <linearGradient id="face" x2=".25" y2="1">
          <stop stopColor="white" />
          <stop offset="1" stopColor="#fff9e7" />
        </linearGradient>
      </defs>
      <path
        d="M5 199Q48 144 120 172T300 145Q340 164 370 219V265H0"
        fill="#c3e6d7"
      />
      <path d="M20 240Q80 190 170 201T375 170V252H20" fill="#a6d7c1" />
      <circle cx="273" cy="54" r="28" fill="#ffda82" />
      <path
        d="M248 66q8-17 21-8c8-17 35-14 37 3 22 0 26 16 10 16h-70q-16-4 2-11"
        fill="#fff"
        opacity=".87"
      />
      <ellipse cx="169" cy="215" rx="87" ry="11" fill="#69ab92" opacity=".35" />
      <path
        d="M172 85q-4-48-55-49-15 46 55 49m1-3q-5-61 64-65 7 62-64 65"
        fill="url(#leaf)"
      />
      <path
        d="M174 92q-3-43 44-59m-44 53q-9-19-41-36"
        stroke="#267c65"
        strokeWidth="5"
        strokeLinecap="round"
      />
      <g stroke="#246c59" strokeWidth="3.6">
        <path
          d="M102 153Q69 123 59 142q-8 21 45 42M227 163q41-36 47-13 4 20-50 34"
          fill="#fff8e8"
        />
        <path
          d="M125 211C67 198 84 81 165 77c92-9 110 122 48 134q-6 23-29 3h-29q-25 20-30-3Z"
          fill="url(#face)"
        />
      </g>
      <g fill="#215745">
        <ellipse cx="144" cy="143" rx="5" ry="7" />
        <ellipse cx="201" cy="143" rx="5" ry="7" />
      </g>
      <path
        d="M163 153q9 12 19 0"
        stroke="#215745"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <g fill="#ffb59d">
        <ellipse cx="128" cy="157" rx="10" ry="5" />
        <ellipse cx="216" cy="157" rx="10" ry="5" />
      </g>
      <path d="M173 201c-36-17-12-34 0-21 12-13 36 4 0 21" fill="#f59978" />
      <g stroke="white" strokeWidth="5" strokeLinecap="round">
        <path d="M60 62v20m-10-10h20m210 41v14m-7-7h14" />
      </g>
    </svg>
  );
}
