import { memo } from 'react';
import { replyLines, type Piece } from './aiChat';
import { MathBlock } from './components';
import './answer-math.css';

function content(piece: Piece, index: number) {
  if (piece.type === 'text' || piece.type === 'bold') return piece.value;
  return <MathBlock key={index} value={piece.value} inline={piece.type === 'inline'} />;
}

const AnswerMath = memo(function AnswerMath({ text }: { text: string }) {
  return (
    <div className="answer-math">
      {replyLines(text).map(({ parts, gap, kind }, i) => (
        <div
          key={i}
          className={'answer-' + kind + (gap ? ' spaced' : '')}
          role={kind === 'heading' ? 'heading' : undefined}
          aria-level={kind === 'heading' ? 4 : undefined}
        >
          {parts.map((part, j) =>
            part.children ? <strong key={j}>{part.children.map(content)}</strong> : content(part, j),
          )}
        </div>
      ))}
    </div>
  );
});

export default AnswerMath;
