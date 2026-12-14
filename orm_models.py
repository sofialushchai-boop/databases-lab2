"""ORM-класи: кожен клас відповідає одній таблиці бази «Музичний фестиваль».
Ключі, типи й обмеження описані так само, як вони вже є в базі (ЛР1 + is_headliner з РГР)."""
from datetime import date
from decimal import Decimal

from sqlalchemy import (Boolean, CheckConstraint, Date, ForeignKey, Integer, Numeric,
                        String, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Organizer(Base):
    """Таблиця organizers - компанії-організатори."""
    __tablename__ = "organizers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(100), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    # 1:M - один організатор проводить багато фестивалів.
    # passive_deletes="all": ORM нічого не робить із фестивалями під час видалення,
    # рішення ухвалює сама база (ON DELETE RESTRICT не дасть видалити).
    festivals: Mapped[list["Festival"]] = relationship(
        back_populates="organizer", passive_deletes="all")


class Festival(Base):
    """Таблиця festivals - фестивалі."""
    __tablename__ = "festivals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str] = mapped_column(String(50), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    organizer_id: Mapped[int] = mapped_column(
        ForeignKey("organizers.id", ondelete="RESTRICT"), nullable=False)

    organizer: Mapped["Organizer"] = relationship(back_populates="festivals")
    # 1:M - у фестивалю багато виступів. Виступи видаляє сама база (ON DELETE CASCADE),
    # тому passive_deletes=True: ORM не завантажує їх перед видаленням.
    lineups: Mapped[list["Lineup"]] = relationship(
        back_populates="festival", passive_deletes=True)
    # M:M - виконавці фестивалю через асоціативну таблицю lineups (тільки для читання)
    artists: Mapped[list["Artist"]] = relationship(
        secondary="lineups", back_populates="festivals", viewonly=True)


class Artist(Base):
    """Таблиця artists - виконавці."""
    __tablename__ = "artists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    genre: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[str] = mapped_column(String(50), nullable=False)

    # 1:M - виконавець має багато виступів (ON DELETE RESTRICT у базі)
    lineups: Mapped[list["Lineup"]] = relationship(
        back_populates="artist", passive_deletes="all")
    # M:M - фестивалі, на яких виступає виконавець
    festivals: Mapped[list["Festival"]] = relationship(
        secondary="lineups", back_populates="artists", viewonly=True)


class Lineup(Base):
    """Таблиця lineups - виступ виконавця на фестивалі (асоціативна сутність M:N)."""
    __tablename__ = "lineups"
    __table_args__ = (
        UniqueConstraint("festival_id", "artist_id", name="uq_lineup_festival_artist"),
        CheckConstraint("fee_amount >= 0", name="lineups_fee_amount_check"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    festival_id: Mapped[int] = mapped_column(
        ForeignKey("festivals.id", ondelete="CASCADE"), nullable=False)
    artist_id: Mapped[int] = mapped_column(
        ForeignKey("artists.id", ondelete="RESTRICT"), nullable=False)
    stage_name: Mapped[str] = mapped_column(String(50), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_headliner: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    festival: Mapped["Festival"] = relationship(back_populates="lineups")
    artist: Mapped["Artist"] = relationship(back_populates="lineups")
