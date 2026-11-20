"""`embeddings` table: the vector of a mail, for one embeddings model."""

from sqlmodel import Field, SQLModel


class Embedding(SQLModel, table=True):
    __tablename__ = "embeddings"

    mail_id: int = Field(foreign_key="mails.id", primary_key=True)
    model: str = Field(primary_key=True)      # vectors of two models are never compared
    vector: bytes                             # float32, little-endian
    text_hash: str                            # sha256 of the embedded text: the vector is redone if it changes
