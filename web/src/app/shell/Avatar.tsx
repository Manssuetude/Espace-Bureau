import { useState } from "react";

interface AvatarProps {
  member: { first_name: string; last_name: string; avatar_url: string | null };
}

/** Photo d'un membre, ou ses initiales. */
export function Avatar({ member }: AvatarProps) {
  const [failed, setFailed] = useState(false);
  if (member.avatar_url && !failed) {
    return (
      <img
        src={member.avatar_url}
        alt=""
        referrerPolicy="no-referrer"
        className="h-10 w-10 shrink-0 rounded-full object-cover"
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ui-border text-sm font-semibold"
    >
      {`${member.first_name.charAt(0)}${member.last_name.charAt(0)}`.toUpperCase()}
    </span>
  );
}
