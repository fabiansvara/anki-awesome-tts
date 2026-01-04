# -*- coding: utf-8 -*-

# AwesomeTTS text-to-speech add-on for Anki
# Copyright (C) 2010-Present  Anki AwesomeTTS Development Team
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""
File generation dialogs
"""

from re import compile as re
from datetime import datetime, timedelta
import aqt.qt

from .base import Dialog, ServiceDialog
from .common import Checkbox, Label, Note
from ..text import RE_SOUNDS

__all__ = ["BrowserGenerator", "EditorGenerator"]


class BrowserGenerator(ServiceDialog):
    """
    Provides a dialog for generating many media files to multiple cards
    from the card browser.
    """

    HELP_USAGE_DESC = "Adding audio to multiple notes"

    HELP_USAGE_SLUG = "Batch-Generation"

    _RE_WHITESPACE = re(r"\s+")
    _RE_FAILED_TAG = re(r"^tts-(.+)-failed-attempt-(\d{8})$")
    _FAILED_TAG_FORMAT = "tts-{service}-failed-attempt-{date}"

    __slots__ = [
        "_browser",  # reference to the current Anki browser window
        "_notes",  # list of Note objects selected when window opened
        "_process",  # state during processing; see accept() method below
    ]

    def __init__(self, browser, *args, **kwargs):
        """
        Sets our title.
        """

        self._browser = browser
        self._notes = None  # set in show()
        self._process = None  # set in accept()

        super(BrowserGenerator, self).__init__(
            title="Add TTS Audio to Selected Notes", *args, **kwargs
        )

    # UI Construction ########################################################

    def _ui_control(self):
        """
        Returns the superclass's text and preview buttons, adding our
        inputs to control the mass generation process, and then the base
        class's cancel/OK buttons.
        """

        header = Label("Fields and Handling")
        header.setFont(self._FONT_HEADER)

        intro = Note()  # see show() for where the text is initialized
        intro.setObjectName("intro")

        layout = super(BrowserGenerator, self)._ui_control()
        layout.addWidget(header)
        layout.addWidget(intro)
        layout.addStretch()
        layout.addLayout(self._ui_control_fields())
        layout.addWidget(self._ui_control_handling())
        layout.addStretch()
        layout.addWidget(self._ui_buttons())

        return layout

    def _ui_control_fields(self):
        """
        Returns a grid layout with the source and destination fields.

        Note that populating the field dropdowns is deferred to the
        show() event handler because the available fields might change
        from call to call.
        """

        source_label = Label("Source Field:")
        source_label.setFont(self._FONT_LABEL)

        source_dropdown = aqt.qt.QComboBox()
        source_dropdown.setObjectName("source")

        dest_label = Label("Destination Field:")
        dest_label.setFont(self._FONT_LABEL)

        dest_dropdown = aqt.qt.QComboBox()
        dest_dropdown.setObjectName("dest")

        layout = aqt.qt.QGridLayout()
        layout.addWidget(source_label, 0, 0)
        layout.addWidget(source_dropdown, 0, 1)
        layout.addWidget(dest_label, 1, 0)
        layout.addWidget(dest_dropdown, 1, 1)

        return layout

    def _ui_control_handling(self):
        """
        Return the append/overwrite radio buttons and behavior checkbox.
        """

        append = aqt.qt.QRadioButton("&Append [sound:xxx] Tag onto Destination Field")
        append.setObjectName("append")
        append.toggled.connect(self._on_handling_toggled)

        overwrite = aqt.qt.QRadioButton(
            "Over&write the Destination Field w/ Media Filename"
        )
        overwrite.setObjectName("overwrite")
        overwrite.toggled.connect(self._on_handling_toggled)

        behavior = Checkbox(object_name="behavior")
        behavior.stateChanged.connect(
            lambda status: self._on_behavior_changed(),
        )

        skip_existing = Checkbox(
            "Skip if Destination Field Already Has Audio", object_name="skip_existing"
        )

        skip_failed = Checkbox(
            "Skip notes that recently failed TTS generation", object_name="skip_failed"
        )
        skip_failed.stateChanged.connect(self._on_skip_failed_changed)

        retry_days_layout = aqt.qt.QHBoxLayout()
        retry_days_label = Label("Retry failed notes after")
        retry_days_spin = aqt.qt.QSpinBox()
        retry_days_spin.setObjectName("retry_days")
        retry_days_spin.setRange(1, 365)
        retry_days_spin.setValue(90)
        retry_days_suffix = Label("days")
        retry_days_layout.addWidget(retry_days_label)
        retry_days_layout.addWidget(retry_days_spin)
        retry_days_layout.addWidget(retry_days_suffix)
        retry_days_layout.addStretch()

        retry_days_widget = aqt.qt.QWidget()
        retry_days_widget.setObjectName("retry_days_widget")
        retry_days_widget.setLayout(retry_days_layout)

        limit_enabled = Checkbox(
            "Limit number of notes to process", object_name="limit_enabled"
        )
        limit_enabled.stateChanged.connect(self._on_limit_enabled_changed)

        limit_count_layout = aqt.qt.QHBoxLayout()
        limit_count_label = Label("Maximum notes:")
        limit_count_spin = aqt.qt.QSpinBox()
        limit_count_spin.setObjectName("limit_count")
        limit_count_spin.setRange(1, 100000)
        limit_count_spin.setValue(100)
        limit_count_layout.addWidget(limit_count_label)
        limit_count_layout.addWidget(limit_count_spin)
        limit_count_layout.addStretch()

        limit_count_widget = aqt.qt.QWidget()
        limit_count_widget.setObjectName("limit_count_widget")
        limit_count_widget.setLayout(limit_count_layout)

        layout = aqt.qt.QVBoxLayout()
        layout.addWidget(append)
        layout.addWidget(overwrite)
        layout.addSpacing(self._SPACING)
        layout.addWidget(behavior)
        layout.addWidget(skip_existing)
        layout.addWidget(skip_failed)
        layout.addWidget(retry_days_widget)
        layout.addWidget(limit_enabled)
        layout.addWidget(limit_count_widget)

        widget = aqt.qt.QWidget()
        widget.setLayout(layout)

        return widget

    def _on_limit_enabled_changed(self):
        """Enable/disable limit count widget based on limit_enabled checkbox."""
        limit_enabled = self.findChild(Checkbox, "limit_enabled")
        limit_count_widget = self.findChild(aqt.qt.QWidget, "limit_count_widget")
        limit_count_widget.setEnabled(limit_enabled.isChecked())

    def _on_skip_failed_changed(self):
        """Enable/disable retry days widget based on skip_failed checkbox."""
        skip_failed = self.findChild(Checkbox, "skip_failed")
        retry_days_widget = self.findChild(aqt.qt.QWidget, "retry_days_widget")
        retry_days_widget.setEnabled(skip_failed.isChecked())

    # Failed attempt tag helpers #############################################

    def _get_service_name_for_tag(self, svc_id):
        """
        Extract the service name from a service ID for use in tags.
        Handles both regular service IDs and group: prefixed IDs.
        """
        if svc_id.startswith("group:"):
            return "group-" + svc_id[6:]
        return svc_id

    def _make_failed_tag(self, service_name):
        """Create a failed attempt tag for the given service."""
        date_str = datetime.now().strftime("%Y%m%d")
        return self._FAILED_TAG_FORMAT.format(service=service_name, date=date_str)

    def _parse_failed_tag(self, tag):
        """
        Parse a failed attempt tag.
        Returns (service_name, date) tuple or None if not a valid failed tag.
        """
        match = self._RE_FAILED_TAG.match(tag)
        if match:
            service_name = match.group(1)
            date_str = match.group(2)
            try:
                date = datetime.strptime(date_str, "%Y%m%d")
                return (service_name, date)
            except ValueError:
                return None
        return None

    def _get_failed_tag_for_service(self, note, service_name):
        """
        Get the failed attempt tag for a specific service on a note.
        Returns the tag string or None if not found.
        """
        for tag in note.tags:
            parsed = self._parse_failed_tag(tag)
            if parsed and parsed[0] == service_name:
                return tag
        return None

    def _has_recent_failed_tag(self, note, service_name, retry_days):
        """
        Check if a note has a recent failed attempt tag for the given service.
        Returns True if there's a failed tag within retry_days.
        """
        cutoff_date = datetime.now() - timedelta(days=retry_days)
        for tag in note.tags:
            parsed = self._parse_failed_tag(tag)
            if parsed and parsed[0] == service_name and parsed[1] > cutoff_date:
                return True
        return False

    def _add_failed_tag(self, note, service_name):
        """Add a failed attempt tag to a note for the given service."""
        # First remove any existing failed tag for this service
        self._remove_failed_tag(note, service_name)
        # Add the new tag
        new_tag = self._make_failed_tag(service_name)
        note.tags.append(new_tag)

    def _remove_failed_tag(self, note, service_name):
        """Remove any failed attempt tag for the given service from a note."""
        note.tags = [
            tag
            for tag in note.tags
            if not (
                self._parse_failed_tag(tag)
                and self._parse_failed_tag(tag)[0] == service_name
            )
        ]

    def _ui_buttons(self):
        """
        Adjust title of the OK button.
        """

        buttons = super(BrowserGenerator, self)._ui_buttons()
        buttons.findChild(aqt.qt.QAbstractButton, "okay").setText("&Generate")

        return buttons

    # Events #################################################################

    def show(self, *args, **kwargs):
        """
        Populate the source and destination dropdowns, recall the
        handling and behavior inputs, and focus the source dropdown.

        Note that the fields are dumped and repopulated each time,
        because the list of fields might change between displays of the
        window.
        """

        self._notes = [
            self._browser.mw.col.getNote(note_id)
            for note_id in self._browser.selectedNotes()
        ]

        self.findChild(Note, "intro").setText(
            '%d note%s selected. Click "Help" for usage hints.'
            % (len(self._notes), "s" if len(self._notes) != 1 else "")
        )

        fields = sorted({field for note in self._notes for field in note.keys()})

        config = self._addon.config

        source = self.findChild(aqt.qt.QComboBox, "source")
        source.clear()
        for field in fields:
            source.addItem(field, field)
        source.setCurrentIndex(max(source.findData(config["last_mass_source"]), 0))

        dest = self.findChild(aqt.qt.QComboBox, "dest")
        dest.clear()
        for field in fields:
            dest.addItem(field, field)
        dest.setCurrentIndex(max(dest.findData(config["last_mass_dest"]), 0))

        self.findChild(
            aqt.qt.QRadioButton,
            "append" if config["last_mass_append"] else "overwrite",
        ).setChecked(True)

        self.findChild(Checkbox, "behavior").setChecked(config["last_mass_behavior"])

        self.findChild(Checkbox, "skip_existing").setChecked(
            config["last_mass_skip_existing"]
        )

        self.findChild(Checkbox, "skip_failed").setChecked(
            config["last_mass_skip_failed"]
        )

        self.findChild(aqt.qt.QSpinBox, "retry_days").setValue(
            config["last_mass_retry_days"]
        )

        self.findChild(Checkbox, "limit_enabled").setChecked(
            config["last_mass_limit_enabled"]
        )

        self.findChild(aqt.qt.QSpinBox, "limit_count").setValue(
            config["last_mass_limit_count"] or 100
        )

        # Initialize widget enabled states
        self._on_skip_failed_changed()
        self._on_limit_enabled_changed()

        super(BrowserGenerator, self).show(*args, **kwargs)

        source.setFocus()

    def accept(self):
        """
        Check to make sure that we have at least one note, pull the
        service options, and kick off the processing.
        """

        now = self._get_all()
        source = now["last_mass_source"]
        dest = now["last_mass_dest"]
        append = now["last_mass_append"]
        behavior = now["last_mass_behavior"]
        skip_existing = now["last_mass_skip_existing"]
        skip_failed = now["last_mass_skip_failed"]
        retry_days = now["last_mass_retry_days"]

        svc_id = now["last_service"]
        service_name = self._get_service_name_for_tag(svc_id)

        # Notes with both source and dest fields
        notes_with_fields = [
            note for note in self._notes if source in note and dest in note
        ]
        skip_no_fields = len(self._notes) - len(notes_with_fields)

        # Filter out notes that already have audio in the destination field
        skip_has_audio = 0
        if skip_existing:
            eligible_notes = [
                note for note in notes_with_fields if not RE_SOUNDS.search(note[dest])
            ]
            skip_has_audio = len(notes_with_fields) - len(eligible_notes)
        else:
            eligible_notes = notes_with_fields

        # Filter out notes that have recently failed for this service
        skip_recent_failed = 0
        if skip_failed:
            notes_before_failed_filter = len(eligible_notes)
            eligible_notes = [
                note
                for note in eligible_notes
                if not self._has_recent_failed_tag(note, service_name, retry_days)
            ]
            skip_recent_failed = notes_before_failed_filter - len(eligible_notes)

        # Apply limit to number of notes to process
        limit_enabled = now["last_mass_limit_enabled"]
        limit_count = now["last_mass_limit_count"]
        limited_count = 0
        if limit_enabled and limit_count > 0 and len(eligible_notes) > limit_count:
            limited_count = len(eligible_notes) - limit_count
            eligible_notes = eligible_notes[:limit_count]

        if not eligible_notes:
            if skip_failed and skip_recent_failed > 0:
                self._alerts(
                    f"Of the {len(self._notes)} notes selected in the browser, "
                    f"all eligible notes have recently failed TTS generation "
                    f"for this service.",
                    self,
                )
            elif skip_existing and skip_has_audio > 0:
                self._alerts(
                    f"Of the {len(self._notes)} notes selected in the browser, "
                    f"all eligible notes already have audio in the '{dest}' field.",
                    self,
                )
            else:
                self._alerts(
                    f"Of the {len(self._notes)} notes selected in the browser, "
                    f"none have both '{source}' and '{dest}' fields."
                    if len(self._notes) > 1
                    else f"The selected note does not have both "
                    f"'{source}' and '{dest}' fields.",
                    self,
                )
            return

        self._disable_inputs()

        options = (
            None
            if svc_id.startswith("group:")
            else now["last_options"][now["last_service"]]
        )

        self._process = {
            "all": now,
            "aborted": False,
            "progress": _Progress(
                maximum=len(eligible_notes),
                on_cancel=self._accept_abort,
                title="Generating MP3s",
                addon=self._addon,
                parent=self,
            ),
            "service": {
                "id": svc_id,
                "name": service_name,
                "options": options,
            },
            "fields": {
                "source": source,
                "dest": dest,
            },
            "handling": {
                "append": append,
                "behavior": behavior,
            },
            "queue": eligible_notes,
            "counts": {
                "total": len(self._notes),
                "elig": len(eligible_notes),
                "skip": len(self._notes) - len(eligible_notes) - limited_count,
                "skip_no_fields": skip_no_fields,
                "skip_has_audio": skip_has_audio,
                "skip_recent_failed": skip_recent_failed,
                "limited": limited_count,
                "done": 0,  # all notes processed
                "okay": 0,  # calls which resulted in a successful MP3
                "fail": 0,  # calls which resulted in an exception
            },
            "failednotes": [],
            "exceptions": {},
            "throttling": {
                "calls": {},  # unthrottled download calls made per service
                "sleep": self._addon.config["throttle_sleep"],
                "threshold": self._addon.config["throttle_threshold"],
            },
        }

        self._browser.mw.checkpoint("AwesomeTTS Batch Update")
        self._process["progress"].show()

        self._accept_next()

    def _accept_abort(self):
        """
        Flags that the user has requested that processing stops.
        """

        self._process["aborted"] = True

    def _accept_next(self):
        """
        Pop the next note off the queue, if not throttled, and process.
        """

        self._accept_update()

        proc = self._process
        throttling = proc["throttling"]

        if proc["aborted"] or not proc["queue"]:
            self._accept_done()
            return

        if (
            throttling["calls"]
            and max(throttling["calls"].values()) >= throttling["threshold"]
        ):
            # at least one service needs a break

            timer = aqt.qt.QTimer()
            throttling["timer"] = timer
            throttling["countdown"] = throttling["sleep"]

            timer.timeout.connect(self._accept_throttled)
            timer.setInterval(1000)
            timer.start()
            return

        note = proc["queue"].pop(0)
        phrase = note[proc["fields"]["source"]]
        phrase = self._addon.strip.from_note(phrase)
        self._accept_update(phrase)

        def done():
            """Count the processed note."""

            proc["counts"]["done"] += 1

        def okay(path):
            """Count the success and update the note."""

            filename = self._browser.mw.col.media.addFile(path)
            dest = proc["fields"]["dest"]
            note[dest] = self._accept_next_output(note[dest], filename)
            proc["counts"]["okay"] += 1

            # Remove any failed attempt tag for this service on success
            service_name = proc["service"]["name"]
            self._remove_failed_tag(note, service_name)

            note.flush()

        def fail(exception, text="Not available by _accept_next.fail"):
            """Count the failure and the unique message."""

            proc["counts"]["fail"] += 1
            proc["failednotes"].append(text)

            message = str(exception)
            if isinstance(message, str):
                message = self._RE_WHITESPACE.sub(" ", message).strip()

            try:
                proc["exceptions"][message] += 1
            except KeyError:
                proc["exceptions"][message] = 1

            # Add a failed attempt tag to the note for this service
            service_name = proc["service"]["name"]
            self._add_failed_tag(note, service_name)
            note.flush()

        def miss(svc_id, count):
            """Count the cache miss."""

            try:
                throttling["calls"][svc_id] += count
            except KeyError:
                throttling["calls"][svc_id] = count

        callbacks = dict(
            done=done,
            okay=okay,
            fail=fail,
            miss=miss,
            # The call to _accept_next() is done via a single-shot QTimer for
            # a few reasons: keep the UI responsive, avoid a "maximum
            # recursion depth exceeded" exception if we hit a string of cached
            # files, and allow time to respond to a "cancel".
            then=lambda: aqt.qt.QTimer.singleShot(0, self._accept_next),
        )

        svc_id = proc["service"]["id"]
        want_human = (
            self._addon.config["filenames_human"] or "{{text}}"
            if self._addon.config["filenames"] == "human"
            else False
        )

        if svc_id.startswith("group:"):
            config = self._addon.config
            self._addon.router.group(
                text=phrase,
                group=config["groups"][svc_id[6:]],
                presets=config["presets"],
                callbacks=callbacks,
                want_human=want_human,
                note=note,
            )
        else:
            self._addon.router(
                svc_id=svc_id,
                text=phrase,
                options=proc["service"]["options"],
                callbacks=callbacks,
                want_human=want_human,
                note=note,
            )

    def _accept_next_output(self, old_value, filename):
        """
        Given a note's old value and our current handling options,
        returns a new note value using the passed filename.
        """

        proc = self._process

        if proc["handling"]["append"]:
            if proc["handling"]["behavior"]:
                return (
                    self._addon.strip.sounds.univ(old_value).strip()
                    + " [sound:%s]" % filename
                )
            elif filename in old_value:
                return old_value
            else:
                return old_value + " [sound:%s]" % filename

        else:
            if proc["handling"]["behavior"]:
                return "[sound:%s]" % filename
            else:
                return filename

    def _accept_throttled(self):
        """
        Called for every "timeout" of the timer during a throttling.
        """

        proc = self._process

        if proc["aborted"]:
            proc["throttling"]["timer"].stop()
            self._accept_done()
            return

        proc["throttling"]["countdown"] -= 1
        self._accept_update()

        if proc["throttling"]["countdown"] <= 0:
            proc["throttling"]["timer"].stop()
            del proc["throttling"]["countdown"]
            del proc["throttling"]["timer"]
            proc["throttling"]["calls"] = {}
            self._accept_next()

    def _accept_update(self, detail=None):
        """
        Update the progress bar and message.
        """

        proc = self._process

        proc["progress"].update(
            label="finished %d of %d%s\n"
            "%d successful, %d failed\n"
            "\n"
            "%s"
            % (
                proc["counts"]["done"],
                proc["counts"]["elig"],
                " (%d skipped)" % proc["counts"]["skip"]
                if proc["counts"]["skip"]
                else "",
                proc["counts"]["okay"],
                proc["counts"]["fail"],
                "sleeping for %d second%s"
                % (
                    proc["throttling"]["countdown"],
                    "s" if proc["throttling"]["countdown"] != 1 else "",
                )
                if (proc["throttling"] and "countdown" in proc["throttling"])
                else " ",
            ),
            value=proc["counts"]["done"],
            detail=detail,
        )

    def _accept_done(self):
        """
        Display statistics and close out the dialog.
        """

        self._browser.model.reset()

        proc = self._process
        proc["progress"].accept()

        messages = [
            "The %d note%s you selected %s been processed. "
            % (
                proc["counts"]["total"],
                "s" if proc["counts"]["total"] != 1 else "",
                "have" if proc["counts"]["total"] != 1 else "has",
            )
            if proc["counts"]["done"] == proc["counts"]["total"]
            else "%d of the %d note%s you selected %s processed. "
            % (
                proc["counts"]["done"],
                proc["counts"]["total"],
                "s" if proc["counts"]["total"] != 1 else "",
                "were" if proc["counts"]["done"] != 1 else "was",
            ),
            self._format_skip_message(proc["counts"])
            if proc["counts"]["skip"]
            else "During processing, ",
        ]

        if proc["counts"]["fail"]:
            if proc["counts"]["okay"]:
                messages.append(
                    "%d note%s successfully updated, but "
                    "%d note%s failed while processing."
                    % (
                        proc["counts"]["okay"],
                        "s were" if proc["counts"]["okay"] != 1 else " was",
                        proc["counts"]["fail"],
                        "s" if proc["counts"]["fail"] != 1 else "",
                    )
                )
            else:
                messages.append("no notes were successfully updated.")

            messages.append("\n\n")

            if len(proc["exceptions"]) == 1:
                messages.append("The following problem was encountered:")
                messages += [
                    "\n%s (%d time%s)" % (message, count, "s" if count != 1 else "")
                    for message, count in proc["exceptions"].items()
                ]
            else:
                messages.append("The following problems were encountered:")
                messages += [
                    "\n- %s (%d time%s)" % (message, count, "s" if count != 1 else "")
                    for message, count in proc["exceptions"].items()
                ]
            messages.append("\n\nThe following note(s) have failed:\n")
            messages.append("".join(f"'{note}', " for note in proc["failednotes"]))

        else:
            messages.append("there were no errors.")

        if proc["aborted"]:
            messages.append("\n\n")
            messages.append(
                "You aborted processing. If you want to rollback the changes "
                "to the notes that were already processed, use the Undo "
                "AwesomeTTS Batch Update option from the Edit menu."
            )

        self._addon.config.update(proc["all"])
        self._disable_inputs(False)
        self._notes = None
        self._process = None

        super(BrowserGenerator, self).accept()

        # this alert is done by way of a singleShot() callback to avoid random
        # crashes on Mac OS X, which happen <5% of the time if called directly
        aqt.qt.QTimer.singleShot(
            0,
            lambda: self._alerts("".join(messages), self._browser),
        )

    def _format_skip_message(self, counts):
        """
        Format the skip message based on skip reasons.
        """
        parts = []
        if counts["skip_no_fields"]:
            parts.append(
                "%d note%s skipped for not having both the source and "
                "destination fields"
                % (
                    counts["skip_no_fields"],
                    "s were" if counts["skip_no_fields"] != 1 else " was",
                )
            )
        if counts["skip_has_audio"]:
            parts.append(
                "%d note%s skipped because the destination field "
                "already contains audio"
                % (
                    counts["skip_has_audio"],
                    "s were" if counts["skip_has_audio"] != 1 else " was",
                )
            )
        if counts["skip_recent_failed"]:
            parts.append(
                "%d note%s skipped due to recent TTS failure"
                % (
                    counts["skip_recent_failed"],
                    "s were" if counts["skip_recent_failed"] != 1 else " was",
                )
            )
        if counts["limited"]:
            parts.append(
                "%d note%s not processed due to limit setting"
                % (
                    counts["limited"],
                    "s were" if counts["limited"] != 1 else " was",
                )
            )
        return "; ".join(parts) + ". Of those remaining, "

    def _get_all(self):
        """
        Adds support for fields and behavior.
        """

        (
            source,
            dest,
            append,
            behavior,
            skip_existing,
            skip_failed,
            retry_days,
            limit_enabled,
            limit_count,
        ) = self._get_field_values()

        # TODO: could be rewritten with {**, **} syntax
        return dict(
            list(super(BrowserGenerator, self)._get_all().items())
            + [
                ("last_mass_append", append),
                ("last_mass_behavior", behavior),
                ("last_mass_dest", dest),
                ("last_mass_limit_count", limit_count),
                ("last_mass_limit_enabled", limit_enabled),
                ("last_mass_retry_days", retry_days),
                ("last_mass_skip_existing", skip_existing),
                ("last_mass_skip_failed", skip_failed),
                ("last_mass_source", source),
            ]
        )

    def _get_field_values(self):
        """
        Returns the user's source and destination fields, append state,
        handling mode, skip existing option, skip failed option, retry days,
        limit enabled, and limit count.
        """

        return (
            self.findChild(aqt.qt.QComboBox, "source").currentText(),
            self.findChild(aqt.qt.QComboBox, "dest").currentText(),
            self.findChild(aqt.qt.QRadioButton, "append").isChecked(),
            self.findChild(Checkbox, "behavior").isChecked(),
            self.findChild(Checkbox, "skip_existing").isChecked(),
            self.findChild(Checkbox, "skip_failed").isChecked(),
            self.findChild(aqt.qt.QSpinBox, "retry_days").value(),
            self.findChild(Checkbox, "limit_enabled").isChecked(),
            self.findChild(aqt.qt.QSpinBox, "limit_count").value(),
        )

    def _on_handling_toggled(self):
        """
        Change the text on the behavior checkbox based on the append
        or overwrite behavior.
        """

        append = self.findChild(aqt.qt.QRadioButton, "append")
        behavior = self.findChild(Checkbox, "behavior")
        behavior.setText(
            "Remove Existing [sound:xxx] Tag(s)"
            if append.isChecked()
            else "Wrap the Filename in [sound:xxx] Tag"
        )
        behavior.setChecked(True)

    def _on_behavior_changed(self):
        """
        Display a warning about bare filenames if user selects the
        override option and disables wrapping the field with a [sound]
        tag.
        """

        if self.isVisible():
            append = self.findChild(aqt.qt.QRadioButton, "append")
            behavior = self.findChild(Checkbox, "behavior")

            if not (append.isChecked() or behavior.isChecked()):
                self._alerts(
                    'Please note that if you use bare filenames, the "Check '
                    'Media" feature in Anki will not detect those audio '
                    "files as in-use, even if you insert the field into your "
                    "templates.",
                    self,
                )


class EditorGenerator(ServiceDialog):
    """
    Provides a dialog for adding single media files from the editors.
    """

    HELP_USAGE_DESC = "Adding audio to a single note"

    HELP_USAGE_SLUG = "editor"

    __slots__ = [
        "_editor",  # reference to one of the editors in the Anki GUI
    ]

    def __init__(self, editor, *args, **kwargs):
        """
        Sets our title.
        """

        self._editor = editor
        super(EditorGenerator, self).__init__(
            title="Add TTS Audio to Note", *args, **kwargs
        )

    # UI Construction ########################################################

    def _ui_control(self):
        """
        Replaces the superclass's version of this with a version that
        returns a "Preview and Record" header, larger text input area,
        and preview button on its own line.
        """

        header = Label("Preview and Record")
        header.setFont(self._FONT_HEADER)

        text = aqt.qt.QTextEdit()
        text.setAcceptRichText(False)
        text.setObjectName("text")
        text.setTabChangesFocus(True)
        text.keyPressEvent = (
            lambda key_event: self.accept()
            if (
                key_event.modifiers() & aqt.qt.Qt.KeyboardModifier.ControlModifier
                and key_event.key()
                in [aqt.qt.Qt.Key.Key_Return, aqt.qt.Qt.Key.Key_Enter]
            )
            else aqt.qt.QTextEdit.keyPressEvent(text, key_event)
        )

        button = aqt.qt.QPushButton("&Preview")
        button.setObjectName("preview")
        button.clicked.connect(self._on_preview)

        layout = aqt.qt.QVBoxLayout()
        layout.addWidget(header)
        layout.addWidget(
            Note(
                "This will be inserted as a [sound] tag and "
                "synchronized with your collection."
            )
        )
        layout.addWidget(text)
        layout.addWidget(button)
        layout.addWidget(self._ui_buttons())

        return layout

    def _ui_buttons(self):
        """
        Adjust title of the OK button.
        """

        buttons = super(EditorGenerator, self)._ui_buttons()
        buttons.findChild(aqt.qt.QAbstractButton, "okay").setText("&Record")

        return buttons

    # Events #################################################################

    def show(self, *args, **kwargs):
        """
        Focus the text area after displaying the dialog.
        """

        super(EditorGenerator, self).show(*args, **kwargs)

        aqt.qt.QTimer.singleShot(0, self._populate_input_field)

    def _populate_input_field(self):
        text = self.findChild(aqt.qt.QTextEdit, "text")
        text.setFocus()

        editor = self._editor
        web = editor.web
        from_note = self._addon.strip.from_note
        from_unknown = self._addon.strip.from_unknown
        app = aqt.qt.QApplication

        self.currentlySelectedFieldIndex = editor.currentField

        def try_clipboard(subtype):
            """Fetch from given system clipboard."""
            return from_unknown(app.clipboard().text(subtype)[0])

        def get_current_field_text():
            if editor.currentField != None:
                # there is currently a selected field
                if editor.note != None:
                    field_value = editor.note.values()[editor.currentField]
                    return field_value
            return False

        for origin in [
            # first, check if user has selected any text
            lambda: from_note(web.selectedText()),
            # then, try extracting from the field
            lambda: from_note(get_current_field_text()),
            # then, try the HTML clipboard
            lambda: try_clipboard("html"),
            # then, try the text clipboard
            lambda: try_clipboard("text"),
        ]:
            try:
                prefill = origin()
            except BaseException:  # e.g. oldaqt.qt.Qt.version, system errors
                continue

            if prefill:
                text.setPlainText(prefill)
                text.selectAll()
                break

    def accept(self):
        """
        Given the user's options and text, calls the service to make a
        recording. If successful, the options are remembered and the MP3
        inserted into the field.
        """

        now = self._get_all()
        text_input, text_value = self._get_service_text()

        def add_audio_tag_to_current_field(path):
            self._addon.config.update(now)
            super(EditorGenerator, self).accept()

            current_field_index = self.currentlySelectedFieldIndex
            if current_field_index != None:
                # there is currently a selected field
                if self._editor.note != None:
                    # add to end of field
                    field_value = self._editor.note.fields[current_field_index]
                    audio_tag = self._editor._addMedia(path)
                    updated_field_value = f"{field_value} {audio_tag}"
                    self._editor.note.fields[current_field_index] = updated_field_value
                    self._editor.set_note(self._editor.note)
                    return

            # if we didn't return at this point, use fallback method
            self._editor.addMedia(path)

        svc_id = now["last_service"]
        text_value = self._addon.strip.from_user(text_value)
        callbacks = dict(
            done=lambda: self._disable_inputs(False),
            okay=add_audio_tag_to_current_field,
            fail=lambda exception, text_value: (
                self._alerts(
                    "Cannot record the input phrase with these "
                    "settings.\n\n%s" % exception,
                    self,
                ),
                text_input.setFocus(),
            ),
        )

        want_human = (
            self._addon.config["filenames_human"] or "{{text}}"
            if self._addon.config["filenames"] == "human"
            else False
        )

        self._disable_inputs()
        if svc_id.startswith("group:"):
            config = self._addon.config
            self._addon.router.group(
                text=text_value,
                group=config["groups"][svc_id[6:]],
                presets=config["presets"],
                callbacks=callbacks,
                want_human=want_human,
                note=self._editor.note,
            )
        else:
            options = now["last_options"][now["last_service"]]
            self._addon.router(
                svc_id=svc_id,
                text=text_value,
                options=options,
                callbacks=callbacks,
                want_human=want_human,
                note=self._editor.note,
            )


class _Progress(Dialog):
    """
    Provides a dialog that can be displayed while processing.
    """

    __slots__ = [
        "_maximum"  # the value we are counting up to
        "_on_cancel"  # callable to invoke if the user hits cancel
    ]

    def __init__(self, maximum, on_cancel, *args, **kwargs):
        """
        Configures our bar's maximum and registers a cancel callback.
        """

        self._maximum = maximum
        self._on_cancel = on_cancel
        super(_Progress, self).__init__(*args, **kwargs)

    # UI Construction ########################################################

    def _ui(self):
        """
        Builds the interface with a status label and progress bar.
        """

        self.setMinimumWidth(500)

        status = Note("Please wait...")
        status.setAlignment(aqt.qt.Qt.AlignmentFlag.AlignCenter)
        status.setObjectName("status")

        progress_bar = aqt.qt.QProgressBar()
        progress_bar.setMaximum(self._maximum)
        progress_bar.setObjectName("bar")

        detail = Note("")
        detail.setAlignment(aqt.qt.Qt.AlignmentFlag.AlignCenter)
        detail.setFixedHeight(100)
        detail.setFont(self._FONT_INFO)
        detail.setObjectName("detail")
        detail.setScaledContents(True)

        layout = super(_Progress, self)._ui()
        layout.addStretch()
        layout.addWidget(status)
        layout.addStretch()
        layout.addWidget(progress_bar)
        layout.addStretch()
        layout.addWidget(detail)
        layout.addStretch()
        layout.addWidget(self._ui_buttons())

        return layout

    def _ui_buttons(self):
        """
        Overrides the default behavior to only have a cancel button.
        """

        buttons = aqt.qt.QDialogButtonBox()
        buttons.setObjectName("buttons")
        buttons.rejected.connect(self.reject)
        buttons.setStandardButtons(aqt.qt.QDialogButtonBox.StandardButton.Cancel)
        buttons.button(aqt.qt.QDialogButtonBox.StandardButton.Cancel).setAutoDefault(
            False
        )

        return buttons

    # Events #################################################################

    def reject(self):
        """
        On cancel, disable the button and call our registered callback.
        """

        self.findChild(aqt.qt.QDialogButtonBox, "buttons").setDisabled(True)
        self._on_cancel()

    def update(self, label, value, detail=None):
        """
        Update the status text and bar.
        """

        self.findChild(Note, "status").setText(label)
        self.findChild(aqt.qt.QProgressBar, "bar").setValue(value)
        if detail:
            self.findChild(Note, "detail").setText(detail)
