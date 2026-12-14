/* Общий блок ошибки + кнопка «повторить» (FR-7.2). */

export default function ErrorBox({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="error-box">
      <p style={{ margin: "0 0 8px" }}>{message}</p>
      {onRetry ? (
        <button className="primary" onClick={onRetry}>
          Повторить
        </button>
      ) : null}
    </div>
  );
}
